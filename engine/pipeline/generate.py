"""Cost-aware generation with approval gates and job recovery."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.approvals.gates import require_gate
from engine.assets.versioning import register_asset, version_path
from engine.credits.budget import add_confirmed_spend, assert_budget
from engine.episodes import load_storyboard
from engine.errors import ApprovalError, BudgetError, RecoveryError, ValidationError
from engine.io_utils import read_yaml
from engine.pipeline.narration import assert_single_narrator, tts_payload
from engine.pipeline.preflight import build_preflight
from engine.pipeline.readiness import assert_episode_ready
from engine.providers.base import GenerationProvider
from engine.schemas.manifest import utc_now
from engine.schemas.project import load_project_config
from engine.state.machine import transition
from engine.state.manifest_store import load_manifest, save_manifest
from engine.state.recovery import TERMINAL_FAIL, TERMINAL_OK, assert_safe_to_submit, recover_interrupted_jobs

SUFFIX = {"image": ".png", "video": ".mp4", "audio": ".wav"}
KIND_DIR = {"image": "images", "video": "videos", "audio": "audio"}


def plan_episode(
    project_path: Path,
    episode_path: Path,
    provider: GenerationProvider | None = None,
) -> dict[str, Any]:
    from engine.pipeline.manual_media import is_manual_generation, plan_manual_production

    config = load_project_config(project_path)
    if is_manual_generation(config):
        return plan_manual_production(project_path, episode_path)
    manifest = load_manifest(episode_path)
    require_gate(manifest, "script")
    from engine.pipeline.story_qa import require_story_qa

    require_story_qa(project_path, episode_path)
    assert_episode_ready(project_path, episode_path, require_models=True)
    return build_preflight(project_path, episode_path, provider)


def generate_episode(
    project_path: Path,
    episode_path: Path,
    provider: GenerationProvider,
    *,
    execute: bool = False,
    confirm_spend: bool = False,
    resume: bool = False,
    only_shot: str | None = None,
) -> dict[str, Any]:
    from engine.pipeline.manual_media import is_manual_generation

    config = load_project_config(project_path)
    if is_manual_generation(config):
        raise ValidationError(
            "This project uses generation.mode: manual. Import website outputs with "
            "`agentic-video episode import-asset`. Do not start CLI generation."
        )
    manifest = load_manifest(episode_path)
    require_gate(manifest, "script")
    require_gate(manifest, "preflight")
    from engine.pipeline.story_qa import require_story_qa

    require_story_qa(project_path, episode_path)
    assert_episode_ready(project_path, episode_path, require_models=True)
    if not execute:
        return {
            "dry_run": True,
            "message": (
                "Paid generation was not started. Re-run with --execute --confirm-spend "
                "after reviewing the estimate."
            ),
            "manifest_state": manifest["state"],
            "estimated_credits": manifest["credits"].get("estimated"),
        }
    if not confirm_spend:
        raise ApprovalError("Paid generation requires --confirm-spend after human approval.")
    assert_budget(manifest)

    if resume or manifest["state"] in {"GENERATING", "FAILED"}:
        recover_interrupted_jobs(manifest, provider)
        save_manifest(episode_path, manifest)

    if manifest["state"] == "PREFLIGHT_APPROVED":
        transition(manifest, "GENERATING")
    elif manifest["state"] in {"REVIEW_REQUIRED", "FINAL_REVIEW", "COMPLETED", "FAILED"}:
        if manifest["state"] != "GENERATING":
            transition(manifest, "GENERATING")
    elif manifest["state"] != "GENERATING":
        raise ValidationError(f"Cannot generate from state {manifest['state']}.")
    save_manifest(episode_path, manifest)

    storyboard = load_storyboard(episode_path)
    narrator = read_yaml(project_path / "narrator.yaml")
    assert_single_narrator(config, narrator, storyboard)
    pending = manifest.get("pending_regeneration")
    target_shot = only_shot or (pending or {}).get("shot_id")
    max_retries = int(config["credits"]["max_retries"])

    try:
        for shot in storyboard["shots"]:
            if target_shot and shot["id"] != target_shot:
                continue
            _generate_shot(
                episode_path,
                manifest,
                provider,
                shot,
                config,
                narrator=narrator,
                max_retries=max_retries,
                allow_new_version=bool(target_shot),
            )
        if target_shot:
            manifest["pending_regeneration"] = None
            # Spending approval is consumed by this paid run.
            manifest["approvals"]["preflight"]["approved"] = False
            manifest["approvals"]["assets"]["approved"] = False
        transition(manifest, "REVIEW_REQUIRED")
        save_manifest(episode_path, manifest)
    except Exception as exc:
        manifest["errors"].append({"at": utc_now(), "message": str(exc)})
        if manifest["state"] == "GENERATING":
            transition(manifest, "FAILED")
        save_manifest(episode_path, manifest)
        raise

    return {"dry_run": False, "state": manifest["state"], "episode_id": manifest["episode_id"]}


def _generate_shot(
    episode_path: Path,
    manifest: dict[str, Any],
    provider: GenerationProvider,
    shot: dict[str, Any],
    config: dict[str, Any],
    *,
    narrator: dict[str, Any],
    max_retries: int,
    allow_new_version: bool = False,
) -> None:
    audio = tts_payload(shot, narrator)
    jobs_for_shot = [
        (
            "image",
            shot.get("image_prompt"),
            config["generation"].get("image_model"),
            provider.generate_image,
        ),
        (
            "video",
            shot.get("video_prompt") or shot.get("image_prompt"),
            config["generation"].get("video_model"),
            provider.generate_video,
        ),
        (
            "audio",
            None if audio is None else audio["prompt"],
            config["generation"].get("audio_model"),
            provider.generate_audio,
        ),
    ]
    version = _peek_next_version(manifest, shot["id"])
    for kind, prompt, model, method in jobs_for_shot:
        if not prompt:
            continue
        if not model:
            raise ValidationError(f"No {kind} model configured for shot {shot['id']}.")
        retry_key = f"{shot['id']}:{kind}"
        retries = int(manifest["retry_counts"].get(retry_key) or 0)
        if retries > max_retries:
            raise ValidationError(f"Retry limit reached for {retry_key}.")
        try:
            assert_safe_to_submit(
                manifest,
                shot["id"],
                kind,
                allow_new_version=allow_new_version,
            )
        except RecoveryError:
            _resume_existing(episode_path, manifest, provider, shot["id"], kind, version)
            continue

        if kind == "audio":
            params = tts_payload(shot, narrator) or {"prompt": prompt}
        else:
            params = {"prompt": prompt, "aspect_ratio": config.get("aspect_ratio", "9:16")}
        if kind == "video":
            params["duration"] = int(shot["duration_seconds"])
        estimate = provider.estimate_cost(str(model), params)
        if not estimate.reliable or estimate.credits is None:
            raise BudgetError(f"No reliable cost estimate for {kind} on {shot['id']}.")
        assert_budget(manifest, additional=estimate.credits)

        job_record = {
            "shot_id": shot["id"],
            "kind": kind,
            "model": model,
            "params": params,
            "job_id": None,
            "status": "submitting",
            "estimated_credits": estimate.credits,
            "submitted_at": utc_now(),
        }
        manifest["jobs"].append(job_record)
        save_manifest(episode_path, manifest)

        result = method(str(model), params)
        job_record["job_id"] = result.job_id
        job_record["status"] = result.status or "submitted"
        save_manifest(episode_path, manifest)

        waited = provider.get_job_status(result.job_id)
        if str(waited.status).lower() not in TERMINAL_OK:
            waiter = getattr(provider, "wait_for_job", None)
            if callable(waiter):
                waited = waiter(result.job_id)
            else:
                waited = provider.get_job_status(result.job_id)
        job_record["status"] = waited.status
        job_record["result_url"] = waited.result_url
        if str(waited.status).lower() in TERMINAL_FAIL:
            manifest["retry_counts"][retry_key] = retries + 1
            raise ValidationError(f"{kind} job failed for {shot['id']}: {waited.status}")

        destination = version_path(
            episode_path, KIND_DIR[kind], shot["id"], version, SUFFIX[kind]
        )
        register_asset(
            manifest,
            shot_id=shot["id"],
            kind=kind,
            path=destination,
            job_id=result.job_id,
            version=version,
        )
        provider.retrieve_asset(result.job_id, destination)
        job_record["asset_path"] = str(destination)
        job_record["version"] = version
        add_confirmed_spend(manifest, estimate.credits)
        save_manifest(episode_path, manifest)


def _peek_next_version(manifest: dict[str, Any], shot_id: str) -> str:
    record = manifest["assets"]["shots"].get(shot_id) or {"versions": {}}
    from engine.assets.versioning import next_version

    return next_version(record.get("versions") or {})


def _resume_existing(
    episode_path: Path,
    manifest: dict[str, Any],
    provider: GenerationProvider,
    shot_id: str,
    kind: str,
    version: str,
) -> None:
    job = next(
        item
        for item in reversed(manifest["jobs"])
        if item.get("shot_id") == shot_id and item.get("kind") == kind
    )
    job_id = job.get("job_id")
    if not job_id:
        raise RecoveryError(
            f"Cannot resume {kind} for {shot_id}: previous submit has no job ID."
        )
    status = provider.get_job_status(str(job_id))
    job["status"] = status.status
    if str(status.status).lower() not in TERMINAL_OK:
        waiter = getattr(provider, "wait_for_job", None)
        if callable(waiter):
            status = waiter(str(job_id))
            job["status"] = status.status
    if str(status.status).lower() not in TERMINAL_OK:
        raise RecoveryError(f"Job {job_id} is not complete ({status.status}).")
    destination = version_path(episode_path, KIND_DIR[kind], shot_id, version, SUFFIX[kind])
    register_asset(
        manifest,
        shot_id=shot_id,
        kind=kind,
        path=destination,
        job_id=str(job_id),
        version=version,
    )
    provider.retrieve_asset(str(job_id), destination)
    job["asset_path"] = str(destination)
    save_manifest(episode_path, manifest)
