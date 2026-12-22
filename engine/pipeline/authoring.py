"""Project authoring mode. External mode keeps Cursor out of story writing."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ValidationError
from engine.io_utils import read_json, read_yaml

INTERNAL = {"mode": "internal", "writer": "cursor"}


def load_authoring(project_path: Path | None) -> dict[str, str]:
    if project_path is None:
        return dict(INTERNAL)
    path = Path(project_path) / "project.yaml"
    if not path.is_file():
        return dict(INTERNAL)
    data = read_yaml(path)
    if not isinstance(data, dict):
        return dict(INTERNAL)
    raw = data.get("authoring")
    if not isinstance(raw, dict):
        return dict(INTERNAL)
    mode = str(raw.get("mode") or "internal").strip() or "internal"
    writer = str(raw.get("writer") or ("claude" if mode == "external" else "cursor")).strip()
    return {"mode": mode, "writer": writer}


def is_external_authoring(project_path: Path | None) -> bool:
    return load_authoring(project_path).get("mode") == "external"


def assert_cursor_may_write(project_path: Path) -> None:
    if is_external_authoring(project_path):
        raise ValidationError(
            "This project uses external authoring. Cursor must export a Claude prompt "
            "and must not choose a topic, write, or rewrite the story."
        )


def assert_external_authoring(project_path: Path) -> dict[str, Any]:
    policy = load_authoring(project_path)
    if policy.get("mode") != "external":
        raise ValidationError("This command is only for projects with authoring.mode: external.")
    return policy


NEW_STORY_REQUIRED = (
    "This project uses external authoring. Claude must invent a new episode. "
    "Cursor must not write, rewrite, or revise a local or Cursor-seeded draft. "
    "Export `agentic-video episode export-prompt --mode NEW_EPISODE`."
)


def claude_new_episode_origin(episode_path: Path) -> bool:
    """True only when the current draft lineage started as a Claude NEW_EPISODE import."""
    manifest = _safe_manifest(episode_path)
    source = (manifest or {}).get("authoring_source")
    if isinstance(source, dict):
        return (
            str(source.get("kind") or "") == "claude_import"
            and str(source.get("origin_mode") or "") == "NEW_EPISODE"
        )
    response_path = Path(episode_path) / "claude-response.json"
    if not response_path.is_file():
        return False
    try:
        response = read_json(response_path)
    except Exception:
        return False
    return isinstance(response, dict) and str(response.get("mode") or "") == "NEW_EPISODE"


def external_needs_new_story(project_path: Path, episode_path: Path) -> bool:
    if not is_external_authoring(project_path):
        return False
    from engine.pipeline.readiness import episode_needs_writing

    if episode_needs_writing(episode_path):
        return True
    return not claude_new_episode_origin(episode_path)


def assert_claude_revision_allowed(project_path: Path, episode_path: Path) -> None:
    assert_external_authoring(project_path)
    if not claude_new_episode_origin(episode_path):
        raise ValidationError(NEW_STORY_REQUIRED)


def record_claude_origin(
    manifest: dict[str, Any],
    *,
    mode: str,
    request_id: str,
    revision: str,
) -> dict[str, Any]:
    previous = manifest.get("authoring_source") if isinstance(manifest.get("authoring_source"), dict) else {}
    if mode == "NEW_EPISODE":
        origin_mode = "NEW_EPISODE"
    elif str(previous.get("origin_mode") or "") == "NEW_EPISODE":
        origin_mode = "NEW_EPISODE"
    else:
        origin_mode = str(mode or "")
    manifest["authoring_source"] = {
        "kind": "claude_import",
        "origin_mode": origin_mode,
        "mode": mode,
        "request_id": request_id,
        "revision": revision,
    }
    return manifest


def _safe_manifest(episode_path: Path) -> dict[str, Any] | None:
    try:
        from engine.state.manifest_store import load_manifest

        return load_manifest(episode_path)
    except Exception:
        return None
