"""Local dashboard actions for usage recording and official account handoffs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.credits.cursor_usage import utc_now, write_usage_snapshot
from engine.errors import ValidationError
from engine.io_utils import read_json, read_text, write_json
from engine.paths import cache_dir, episode_dir, project_dir, workspace_dir
from engine.pipeline.authoring import is_external_authoring
from engine.pipeline.external_handoff import export_claude_prompt, import_claude_response
from engine.pipeline.reel_reference import export_muse_prompt, import_muse_notes, load_reel_reference_config
from engine.privacy import scan_text_for_secrets

CONNECT_FILE = "manual-connect.json"
OFFICIAL_URLS = {
    "cursor_usage": "https://cursor.com/dashboard",
    "muse": "https://muse.ai/",
    "claude": "https://claude.ai/",
    "instagram": "https://www.instagram.com/accounts/login/",
}
CONNECT_TARGETS = {"muse", "claude", "instagram"}


def connect_state(root: Path) -> dict[str, Any]:
    payload = _read_connect(root)
    return {
        "urls": dict(OFFICIAL_URLS),
        "confirmed": {
            name: bool((payload.get(name) or {}).get("confirmed_at"))
            for name in sorted(CONNECT_TARGETS)
        },
        "records": payload,
        "password_fields": False,
    }


def record_cursor_usage(percent_used: Any, *, root: Path) -> dict[str, Any]:
    try:
        value = float(percent_used)
    except (TypeError, ValueError) as exc:
        raise ValidationError("percent_used must be a number.") from exc
    return write_usage_snapshot(value, root=root, source="dashboard_user_reported")


def confirm_official_connect(target: str, *, root: Path) -> dict[str, Any]:
    name = str(target or "").strip().lower()
    if name not in CONNECT_TARGETS:
        raise ValidationError("Connect target must be muse, claude, or instagram.")
    _require_workspace(root)
    payload = _read_connect(root)
    payload[name] = {
        "confirmed_at": utc_now(),
        "method": "official_browser",
        "url": OFFICIAL_URLS[name],
        "verified_by_import": False,
        "note": (
            "The user confirmed the official account flow in the browser. "
            "This is not a password login and not proof that a later paste succeeded."
        ),
    }
    _write_connect(root, payload)
    return {"target": name, "status": "USER_CONFIRMED", "record": payload[name]}


def export_project_muse_prompt(project_name: str, *, root: Path, pages: list[str] | None = None) -> dict[str, Any]:
    project_path = _project(project_name, root)
    return export_muse_prompt(project_path, pages=pages or [], root=root)


def import_project_muse_paste(project_name: str, pasted: str, *, root: Path) -> dict[str, Any]:
    _reject_secrets(pasted)
    return import_muse_notes(_project(project_name, root), pasted, root=root)


def export_episode_claude_prompt(
    project_name: str,
    episode_id: str,
    *,
    root: Path,
    blank: str = "",
    mode: str = "NEW_EPISODE",
) -> dict[str, Any]:
    project_path = _project(project_name, root)
    if not is_external_authoring(project_path):
        raise ValidationError("Claude prompt export is for authoring.mode: external.")
    episode_path = episode_dir(project_name, episode_id, root)
    if not episode_path.is_dir():
        raise ValidationError(f"Episode not found: {episode_id}")
    return export_claude_prompt(project_path, episode_path, mode=mode, blank=blank)


def import_episode_claude_paste(
    project_name: str,
    episode_id: str,
    pasted: str,
    *,
    root: Path,
) -> dict[str, Any]:
    _reject_secrets(pasted)
    project_path = _project(project_name, root)
    episode_path = episode_dir(project_name, episode_id, root)
    if not episode_path.is_dir():
        raise ValidationError(f"Episode not found: {episode_id}")
    return import_claude_response(project_path, episode_path, pasted)


def read_handoff_prompt(
    project_name: str,
    *,
    root: Path,
    kind: str,
    episode_id: str = "",
) -> dict[str, Any]:
    project_path = _project(project_name, root)
    if kind == "muse":
        path = project_path / "references" / "muse-reel-prompt.md"
        config = load_reel_reference_config(project_path)
        return {
            "kind": "muse",
            "exists": path.is_file(),
            "path": "references/muse-reel-prompt.md",
            "text": read_text(path) if path.is_file() else "",
            "pages": config.get("pages") or [],
        }
    if kind == "claude":
        if not episode_id:
            raise ValidationError("Claude prompt needs an episode id.")
        episode_path = episode_dir(project_name, episode_id, root)
        handoff = episode_path / "handoff"
        candidates = [
            handoff / "new_episode-prompt.md",
            handoff / "revise_episode-prompt.md",
        ]
        path = next((item for item in candidates if item.is_file()), candidates[0])
        return {
            "kind": "claude",
            "exists": path.is_file(),
            "path": str(path.relative_to(project_path)).replace("\\", "/") if path.is_file() else "",
            "text": read_text(path) if path.is_file() else "",
            "episode_id": episode_id,
        }
    raise ValidationError("Prompt kind must be muse or claude.")


def _project(name: str, root: Path) -> Path:
    path = project_dir(name, root)
    if not path.is_dir():
        raise ValidationError(f"Project not found: {name}")
    return path


def _require_workspace(root: Path) -> Path:
    workspace = workspace_dir(root)
    if not workspace.is_dir():
        raise ValidationError("Create the private workspace with agentic-video init first.")
    return workspace


def _connect_path(root: Path) -> Path:
    return cache_dir(root) / CONNECT_FILE


def _read_connect(root: Path) -> dict[str, Any]:
    path = _connect_path(root)
    if not path.is_file():
        return {}
    try:
        data = read_json(path)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_connect(root: Path, payload: dict[str, Any]) -> None:
    write_json(_connect_path(root), payload)


def _reject_secrets(text: str) -> None:
    if scan_text_for_secrets(text or ""):
        raise ValidationError("The paste looks like it contains secret material. Import stopped.")
