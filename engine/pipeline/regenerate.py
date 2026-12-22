"""Targeted regeneration that preserves approved assets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.assets.versioning import approved_versions_preserved
from engine.credits.budget import record_estimate
from engine.episodes import load_storyboard
from engine.errors import ValidationError
from engine.io_utils import read_yaml
from engine.pipeline.narration import tts_payload
from engine.pipeline.readiness import assert_episode_ready
from engine.providers.base import GenerationProvider
from engine.schemas.project import load_project_config
from engine.state.manifest_store import load_manifest, save_manifest


def prepare_regeneration(
    project_path: Path,
    episode_path: Path,
    shot_id: str,
    provider: GenerationProvider | None = None,
) -> dict[str, Any]:
    assert_episode_ready(project_path, episode_path, require_models=True)
    config = load_project_config(project_path)
    storyboard = load_storyboard(episode_path)
    manifest = load_manifest(episode_path)
    shot = next((item for item in storyboard["shots"] if item["id"] == shot_id), None)
    if shot is None:
        raise ValidationError(f"Unknown shot: {shot_id}")
    narrator = read_yaml(project_path / "narrator.yaml")
    audio = tts_payload(shot, narrator)

    preserved = approved_versions_preserved(manifest, shot_id)
    items = []
    total = 0.0
    reliable = True
    generation = config.get("generation") or {}
    planned = [
        ("image", shot.get("image_prompt"), generation.get("image_model")),
        ("video", shot.get("video_prompt") or shot.get("image_prompt"), generation.get("video_model")),
        ("audio", None if audio is None else audio["prompt"], generation.get("audio_model")),
    ]
    for kind, prompt, model in planned:
        if not prompt:
            continue
        if kind == "audio":
            params = audio or {"prompt": prompt}
        else:
            params = {"prompt": prompt, "aspect_ratio": config.get("aspect_ratio", "9:16")}
        if kind == "video":
            params["duration"] = int(shot["duration_seconds"])
        estimate = None
        if provider and model:
            estimate = provider.estimate_cost(str(model), params)
        reliable_item = bool(estimate and estimate.reliable and estimate.credits is not None)
        if not reliable_item:
            reliable = False
        else:
            total += float(estimate.credits)
        items.append(
            {
                "kind": kind,
                "model": model,
                "params": params,
                "credits": None if not estimate else estimate.credits,
                "reliable": reliable_item,
            }
        )

    budget = float(config["credits"]["per_episode_budget"])
    record_estimate(
        manifest,
        estimated=total if reliable else None,
        source="provider" if provider else None,
        reliable=reliable,
        budget=budget,
    )
    manifest["pending_regeneration"] = {
        "shot_id": shot_id,
        "preserved_approved_versions": preserved,
        "items": items,
        "estimated_credits": total if reliable else None,
        "estimate_reliable": reliable,
    }
    # Extra spend requires a fresh preflight approval.
    manifest["approvals"]["preflight"]["approved"] = False
    save_manifest(episode_path, manifest)
    return {
        "shot_id": shot_id,
        "preserved_approved_versions": preserved,
        "unaffected_shots": [item["id"] for item in storyboard["shots"] if item["id"] != shot_id],
        "estimated_credits": total if reliable else None,
        "estimate_reliable": reliable,
        "approval_required": True,
        "message": (
            f"Regeneration prepared for {shot_id}. Approved assets were preserved. "
            "Approve spending again, then run generate --execute --confirm-spend."
        ),
    }
