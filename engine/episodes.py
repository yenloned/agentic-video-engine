"""Episode creation and local file helpers."""

from __future__ import annotations

import shutil
from pathlib import Path

from engine.errors import ValidationError
from engine.io_utils import read_json, write_json, write_text
from engine.paths import episode_dir, project_dir, validate_episode_id
from engine.schemas.manifest import new_manifest
from engine.schemas.project import load_project_config
from engine.schemas.storyboard import validate_storyboard
from engine.state.manifest_store import save_manifest

DEFAULT_SCRIPT = """# Episode script

Replace this placeholder with the approved script.

Narration should be explicit. Do not assume automatic speech alignment.
"""

DEFAULT_STORYBOARD = {
    "episode_id": "",
    "aspect_ratio": "9:16",
    "shots": [
        {
            "id": "shot-001",
            "order": 1,
            "duration_seconds": 4,
            "image_prompt": "A courier waits under a streetlamp at dusk, watercolor documentary style.",
            "video_prompt": "Slow push-in as the courier looks down the empty street.",
            "narration": "The city held its breath before the last delivery.",
            "trim_start": 0,
            "trim_end": None,
        }
    ],
    "captions": [
        {
            "start": 0.0,
            "end": 3.5,
            "text": "The city held its breath before the last delivery.",
        }
    ],
}


def create_episode(
    project_name: str,
    episode_id: str,
    *,
    script_path: Path | None = None,
    storyboard_path: Path | None = None,
    root: Path | None = None,
) -> Path:
    episode_id = validate_episode_id(episode_id)
    project_path = project_dir(project_name, root)
    load_project_config(project_path)
    path = episode_dir(project_name, episode_id, root)
    if path.exists():
        raise ValidationError(f"Episode already exists: {episode_id}")
    from engine.pipeline.authoring import is_external_authoring

    if is_external_authoring(project_path) and (script_path or storyboard_path):
        raise ValidationError(
            "This project uses external authoring. Create the episode with placeholders, "
            "then import Claude's JSON response. Do not attach a Cursor-written script or storyboard."
        )
    path.mkdir(parents=True, exist_ok=False)
    (path / "assets" / "images").mkdir(parents=True)
    (path / "assets" / "videos").mkdir(parents=True)
    (path / "assets" / "audio").mkdir(parents=True)

    if script_path:
        shutil.copyfile(script_path, path / "script.md")
    else:
        write_text(path / "script.md", DEFAULT_SCRIPT)

    if storyboard_path:
        storyboard = validate_storyboard(read_json(storyboard_path))
    else:
        storyboard = validate_storyboard(dict(DEFAULT_STORYBOARD))
    storyboard["episode_id"] = episode_id
    write_json(path / "storyboard.json", storyboard)

    config = load_project_config(project_path)
    manifest = new_manifest(project_id=project_name, episode_id=episode_id)
    generation = config.get("generation") or {}
    manifest["generation"]["image_model"] = str(generation.get("image_model") or "")
    manifest["generation"]["video_model"] = str(generation.get("video_model") or "")
    manifest["generation"]["audio_model"] = str(generation.get("audio_model") or "")
    manifest["credits"]["budget"] = config["credits"]["per_episode_budget"]
    save_manifest(path, manifest)
    return path


def load_storyboard(episode_path: Path) -> dict:
    return validate_storyboard(read_json(episode_path / "storyboard.json"))
