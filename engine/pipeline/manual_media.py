"""Manual Higgsfield website workflow: export prompts, import local media."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from engine.approvals.gates import require_gate
from engine.assets.versioning import next_version, register_asset, version_path
from engine.episodes import load_storyboard
from engine.errors import ValidationError
from engine.io_utils import read_yaml, write_json, write_text
from engine.paths import validate_shot_id
from engine.pipeline.narration import tts_payload
from engine.pipeline.validate import probe_media
from engine.schemas.manifest import utc_now
from engine.schemas.project import load_project_config
from engine.state.machine import transition
from engine.state.manifest_store import load_manifest, save_manifest

KIND_DIR = {"image": "images", "video": "videos", "audio": "audio"}
KIND_SUFFIX = {
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".mov", ".webm", ".mkv"},
    "audio": {".wav", ".mp3", ".aac", ".m4a", ".flac"},
}
STORED_SUFFIX = {"image": ".png", "video": ".mp4", "audio": ".wav"}


def is_manual_generation(config: dict[str, Any]) -> bool:
    generation = config.get("generation") or {}
    return str(generation.get("mode") or "cli").strip() == "manual"


def plan_manual_production(project_path: Path, episode_path: Path) -> dict[str, Any]:
    config = load_project_config(project_path)
    if not is_manual_generation(config):
        raise ValidationError("Manual production requires generation.mode: manual in project.yaml.")
    manifest = load_manifest(episode_path)
    require_gate(manifest, "script")
    from engine.pipeline.readiness import assert_episode_ready
    from engine.pipeline.story_qa import require_story_qa

    require_story_qa(project_path, episode_path)
    assert_episode_ready(project_path, episode_path, require_models=False)
    storyboard = load_storyboard(episode_path)
    narrator = read_yaml(project_path / "narrator.yaml")
    tasks = _build_tasks(project_path, episode_path, storyboard, config, narrator)
    handoff_dir = episode_path / "handoff" / "manual"
    handoff_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for task in tasks:
        path = handoff_dir / f"{task['task_id']}.md"
        write_text(path, task["prompt"])
        written.append(
            {
                "task_id": task["task_id"],
                "path": str(path),
                "kind": task["kind"],
                "shot_id": task["shot_id"],
            }
        )
    manifest_path = episode_path / "manifests" / "manual-tasks.json"
    payload = {
        "project_id": manifest["project_id"],
        "episode_id": manifest["episode_id"],
        "provider": "higgsfield_manual",
        "estimate_reliable": False,
        "estimate_source": "manual_website",
        "estimated_credits": None,
        "tasks": written,
        "updated_at": utc_now(),
    }
    write_json(manifest_path, payload)
    manifest["credits"]["estimated"] = None
    manifest["credits"]["estimate_source"] = "manual_website"
    manifest["credits"]["estimate_reliable"] = False
    manifest["manual_production"] = {
        "status": "WAITING_FOR_HUMAN",
        "task_manifest": str(manifest_path),
        "prompt_dir": str(handoff_dir),
    }
    save_manifest(episode_path, manifest)
    return payload


def import_manual_asset(
    project_path: Path,
    episode_path: Path,
    *,
    shot_id: str,
    kind: str,
    source: Path,
    new_attempt: bool = False,
) -> dict[str, Any]:
    config = load_project_config(project_path)
    if not is_manual_generation(config):
        raise ValidationError("Manual import requires generation.mode: manual in project.yaml.")
    shot_id = validate_shot_id(shot_id)
    if kind not in KIND_DIR:
        raise ValidationError("kind must be image, video, or audio.")
    source = Path(source)
    if not source.is_file():
        raise ValidationError(f"Imported file does not exist: {source}")
    suffix = source.suffix.lower()
    if suffix not in KIND_SUFFIX[kind]:
        raise ValidationError(f"{kind} import does not accept {suffix or 'a missing suffix'}.")

    manifest = load_manifest(episode_path)
    require_gate(manifest, "script")
    require_gate(manifest, "preflight")
    storyboard = load_storyboard(episode_path)
    if not any(shot["id"] == shot_id for shot in storyboard["shots"]):
        raise ValidationError(f"Unknown shot: {shot_id}")

    probe = _probe_import(source, kind)
    record = (manifest.get("assets") or {}).get("shots", {}).get(shot_id) or {"versions": {}}
    selected = record.get("selected_version")
    selected_entry = (record.get("versions") or {}).get(selected or "") or {}
    if selected_entry.get("approved") or new_attempt or (selected_entry.get("paths") or {}).get(kind):
        version = next_version(record.get("versions") or {})
    else:
        version = selected or next_version(record.get("versions") or {})

    destination = version_path(
        episode_path,
        KIND_DIR[kind],
        shot_id,
        version,
        STORED_SUFFIX[kind] if suffix != STORED_SUFFIX[kind] else suffix,
    )
    if destination.exists():
        raise ValidationError(f"Refusing to overwrite existing asset: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)
    register_asset(
        manifest,
        shot_id=shot_id,
        kind=kind,
        path=destination,
        version=version,
    )
    imports = manifest.setdefault("manual_imports", [])
    imports.append(
        {
            "shot_id": shot_id,
            "kind": kind,
            "version": version,
            "source_name": source.name,
            "stored_path": str(destination),
            "probe": probe,
            "imported_at": utc_now(),
        }
    )
    missing = missing_manual_assets(episode_path, manifest, storyboard)
    if manifest["state"] == "PREFLIGHT_APPROVED":
        transition(manifest, "GENERATING")
    if not missing and manifest["state"] == "GENERATING":
        transition(manifest, "REVIEW_REQUIRED")
    save_manifest(episode_path, manifest)
    return {
        "shot_id": shot_id,
        "kind": kind,
        "version": version,
        "path": str(destination),
        "probe": probe,
        "missing": missing,
        "state": manifest["state"],
    }


def missing_manual_assets(
    episode_path: Path,
    manifest: dict[str, Any] | None = None,
    storyboard: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    manifest = manifest or load_manifest(episode_path)
    storyboard = storyboard or load_storyboard(episode_path)
    missing: list[dict[str, str]] = []
    for shot in storyboard["shots"]:
        shot_id = shot["id"]
        record = (manifest.get("assets") or {}).get("shots", {}).get(shot_id) or {}
        selected = record.get("selected_version")
        paths = ((record.get("versions") or {}).get(selected or "") or {}).get("paths") or {}
        needed = ["video"]
        if str(shot.get("image_prompt") or "").strip():
            needed.append("image")
        if str(shot.get("narration") or "").strip():
            needed.append("audio")
        for kind in needed:
            path = Path(paths[kind]) if paths.get(kind) else None
            if path is None or not path.is_file():
                missing.append({"shot_id": shot_id, "kind": kind})
    return missing


def _build_tasks(
    project_path: Path,
    episode_path: Path,
    storyboard: dict[str, Any],
    config: dict[str, Any],
    narrator: dict[str, Any],
) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    generation = config.get("generation") or {}
    sheets = project_path / "references" / "character-sheets"
    for shot in storyboard["shots"]:
        shot_id = shot["id"]
        items = [
            ("image", shot.get("image_prompt"), generation.get("image_model")),
            ("video", shot.get("video_prompt") or shot.get("image_prompt"), generation.get("video_model")),
        ]
        audio = tts_payload(shot, narrator)
        if audio is not None:
            items.append(("audio", audio.get("prompt"), generation.get("audio_model")))
        for kind, prompt, model in items:
            if not str(prompt or "").strip():
                continue
            task_id = f"{episode_path.name}-{shot_id}-{kind}"
            prompt_text = "\n".join(
                [
                    f"# Manual Higgsfield task {task_id}",
                    "",
                    "This is a website handoff. Do not invent a model ID or a price.",
                    "Generate the media on the Higgsfield website, download the file, then import it.",
                    "",
                    f"- Project: {project_path.name}",
                    f"- Episode: {episode_path.name}",
                    f"- Shot: {shot_id}",
                    f"- Kind: {kind}",
                    f"- Aspect ratio: {config.get('aspect_ratio')}",
                    f"- Duration seconds: {shot.get('duration_seconds')}",
                    f"- Configured model: {model or 'UNSET. Confirm the live website model before generating.'}",
                    f"- Character sheets: {sheets if sheets.is_dir() else 'none on disk'}",
                    "",
                    "## Prompt",
                    str(prompt).strip(),
                    "",
                    "## After generation",
                    "Save the downloaded file privately, then run:",
                    (
                        "agentic-video episode import-asset "
                        f"--project {project_path.name} --episode {episode_path.name} "
                        f"--shot {shot_id} --kind {kind} --from-file path/to/downloaded-file"
                    ),
                    "",
                    "A website Unlimited allowance does not apply to MCP or CLI generation.",
                    "Do not paste passwords or tokens into chat.",
                ]
            )
            tasks.append(
                {
                    "task_id": task_id,
                    "shot_id": shot_id,
                    "kind": kind,
                    "prompt": prompt_text,
                }
            )
    if not tasks:
        raise ValidationError("No manual generation tasks could be built from the storyboard.")
    return tasks


def _probe_import(path: Path, kind: str) -> dict[str, Any]:
    payload = probe_media(path)
    streams = payload.get("streams") or []
    wanted = "video" if kind in {"image", "video"} else "audio"
    match = next((item for item in streams if item.get("codec_type") == wanted), None)
    if match is None and kind == "image":
        match = next((item for item in streams if item.get("codec_type") == "video"), None)
    if match is None:
        raise ValidationError(f"Imported {kind} has no {wanted} stream.")
    duration = float((payload.get("format") or {}).get("duration") or match.get("duration") or 0)
    if kind != "image" and duration <= 0:
        raise ValidationError(f"Imported {kind} has no usable duration.")
    return {
        "codec": match.get("codec_name"),
        "width": match.get("width"),
        "height": match.get("height"),
        "duration": duration,
    }
