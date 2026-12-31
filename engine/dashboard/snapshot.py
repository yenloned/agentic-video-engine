"""Build a read-only snapshot of the private workspace."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.dashboard.connections import build_project_readiness, inspect_connections
from engine.dashboard.guidelines import (
    inspect_setup,
    list_private_projects,
    pipeline_guidelines,
    project_next_steps,
    workspace_next_steps,
)
from engine.errors import PipelineError, ValidationError
from engine.io_utils import read_json, read_text, read_yaml
from engine.paths import projects_dir, repo_root, workspace_dir
from engine.pipeline.character_sheets import inspect_character_sheets
from engine.pipeline.readiness import check_project_customization
from engine.pipeline.reel_reference import inspect_reel_reference, usable_reel_style_text

REFERENCE_FILES = (
    "references.md",
    "format-reference.md",
    "references/README.md",
    "references/reel-style.md",
    "references/muse-reel-prompt.md",
    "references/reel-reference-import.md",
    "references/reel-reference-status.json",
)
PROJECT_FILES = (
    "project.yaml",
    "characters.yaml",
    "character-bible.md",
    "art-style.md",
    "storytelling.md",
    "creative-direction.md",
    "narrator.yaml",
    "narrator-bible.md",
    "scriptwriting-rules.md",
    "quality-checklist.md",
    "production-guidelines.md",
    "branding.md",
    "references.md",
    "format-reference.md",
)
EPISODE_FILES = (
    "manifest.json",
    "script.md",
    "storyboard.json",
    "story-logic.json",
    "review.json",
    "story-qa.json",
)
TEXT_SUFFIXES = {".md", ".yaml", ".yml", ".json", ".txt"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_TEXT_CHARS = 20_000


def build_workspace_snapshot(root: Path | None = None) -> dict[str, Any]:
    repo = root or repo_root()
    workspace = workspace_dir(repo)
    setup = inspect_setup(repo)
    connections = inspect_connections(repo)
    projects = [
        build_project_snapshot(name, repo, connections=connections) for name in list_private_projects(repo)
    ]
    return {
        "workspace": str(workspace),
        "workspace_exists": workspace.is_dir(),
        "project_count": len(projects),
        "projects": projects,
        "layout_example": "examples/sample-project/",
        "read_only": False,
        "setup": setup,
        "connections": connections,
        "guidelines": pipeline_guidelines(),
        "next_steps": workspace_next_steps(setup),
    }


def build_project_snapshot(
    name: str,
    root: Path | None = None,
    connections: dict[str, Any] | None = None,
) -> dict[str, Any]:
    repo = root or repo_root()
    project_path = projects_dir(repo) / name
    project_yaml = _read_mapping(project_path / "project.yaml")
    characters_doc = _read_mapping(project_path / "characters.yaml")
    customization = _safe_report(lambda: check_project_customization(project_path, root=repo))
    sheets = _safe_report(lambda: inspect_character_sheets(project_path))
    reels = _reel_dashboard_status(project_path, repo)
    episodes = []
    episodes_dir = project_path / "episodes"
    if episodes_dir.is_dir():
        for episode_path in sorted(path for path in episodes_dir.iterdir() if path.is_dir()):
            episodes.append(_episode_snapshot(project_path, episode_path))
    snapshot = {
        "id": name,
        "path": str(project_path),
        "language": project_yaml.get("language"),
        "aspect_ratio": project_yaml.get("aspect_ratio"),
        "story_pov": project_yaml.get("story_pov") or {"mode": "selectable"},
        "authoring": project_yaml.get("authoring") or {"mode": "internal"},
        "platforms": project_yaml.get("platforms") or {},
        "branding": project_yaml.get("branding") or {},
        "character_references_required": bool(project_yaml.get("character_references_required")),
        "reel_reference": project_yaml.get("reel_reference") or {},
        "generation": {
            "mode": str((project_yaml.get("generation") or {}).get("mode") or "cli"),
            "image_model": (project_yaml.get("generation") or {}).get("image_model") or "",
            "video_model": (project_yaml.get("generation") or {}).get("video_model") or "",
            "audio_model": (project_yaml.get("generation") or {}).get("audio_model") or "",
        },
        "characters": [
            {
                "id": character.get("id"),
                "name": character.get("name"),
                "role": character.get("role"),
            }
            for character in (characters_doc.get("characters") or [])
            if isinstance(character, dict)
        ],
        "customization": customization,
        "character_sheets": sheets,
        "reel_reference_status": reels,
        "references": _reference_snapshot(project_path),
        "files": _project_files(project_path),
        "episodes": episodes,
        "tree": _tree(project_path, project_path),
    }
    snapshot["next_steps"] = project_next_steps(snapshot)
    snapshot["readiness"] = build_project_readiness(
        snapshot,
        connections if connections is not None else inspect_connections(repo),
    )
    return snapshot


def resolve_workspace_file(project_name: str, relative: str, root: Path | None = None) -> Path:
    repo = root or repo_root()
    project_path = (projects_dir(repo) / project_name).resolve()
    projects_root = projects_dir(repo).resolve()
    if projects_root not in project_path.parents and project_path != projects_root:
        raise ValidationError("Project path is outside the private workspace.")
    target = (project_path / relative).resolve()
    if project_path not in target.parents and target != project_path:
        raise ValidationError("Requested file is outside the private project.")
    if not target.is_file():
        raise ValidationError(f"File not found: {relative}")
    return target


def read_workspace_text(project_name: str, relative: str, root: Path | None = None) -> dict[str, Any]:
    path = resolve_workspace_file(project_name, relative, root=root)
    if path.suffix.lower() not in TEXT_SUFFIXES:
        raise ValidationError("Only text workspace files can be previewed.")
    text = path.read_text(encoding="utf-8")
    truncated = len(text) > MAX_TEXT_CHARS
    return {
        "project": project_name,
        "path": relative.replace("\\", "/"),
        "text": text[:MAX_TEXT_CHARS],
        "truncated": truncated,
    }


def _episode_snapshot(project_path: Path, episode_path: Path) -> dict[str, Any]:
    manifest = _read_mapping(episode_path / "manifest.json")
    storyboard = _read_mapping(episode_path / "storyboard.json")
    shots = storyboard.get("shots") or []
    return {
        "id": episode_path.name,
        "state": manifest.get("state") or "UNKNOWN",
        "stage": manifest.get("stage"),
        "status": manifest.get("status"),
        "script_version": manifest.get("script_version"),
        "storyboard_version": manifest.get("storyboard_version"),
        "ready_for_human_review": bool(manifest.get("ready_for_human_review")),
        "approvals": {
            gate: bool(((manifest.get("approvals") or {}).get(gate) or {}).get("approved"))
            for gate in ("script", "preflight", "assets", "final")
        },
        "manual_handoff": (manifest.get("manual_handoff") or {}).get("status"),
        "shot_count": len(shots) if isinstance(shots, list) else 0,
        "caption_count": len(storyboard.get("captions") or []),
        "has_script": (episode_path / "script.md").is_file(),
        "has_storyboard": (episode_path / "storyboard.json").is_file(),
        "files": [name for name in EPISODE_FILES if (episode_path / name).is_file()],
        "outputs": _list_outputs(project_path / "outputs"),
    }


def _reel_dashboard_status(project_path: Path, root: Path) -> dict[str, Any]:
    report = _safe_report(lambda: inspect_reel_reference(project_path, root=root))
    files = {
        "prompt": (project_path / "references" / "muse-reel-prompt.md").is_file(),
        "style": (project_path / "references" / "reel-style.md").is_file(),
        "imported_paste": (project_path / "references" / "reel-reference-import.md").is_file(),
        "status_file": (project_path / "references" / "reel-reference-status.json").is_file(),
    }
    name = project_path.name
    report["files"] = files
    report["prompt_exported"] = files["prompt"]
    report["awaiting_muse"] = report.get("status") == "AWAITING_MANUAL_INPUT"
    report["commands"] = {
        "check": f"agentic-video project reel-reference {name} check",
        "export": f"agentic-video project reel-reference {name} export-prompt",
        "import": (
            f"agentic-video project reel-reference {name} import --from-file path/to/muse-paste.md"
        ),
    }
    report["dashboard_read_only"] = True
    return report


def _reference_snapshot(project_path: Path) -> dict[str, Any]:
    files = []
    for relative in REFERENCE_FILES:
        path = project_path / relative
        files.append(
            {
                "path": relative,
                "exists": path.is_file(),
                "preview": _preview(path) if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES else "",
            }
        )
    sheets_dir = project_path / "references" / "character-sheets"
    sheet_files = []
    if sheets_dir.is_dir():
        for path in sorted(sheets_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                sheet_files.append(str(path.relative_to(project_path)).replace("\\", "/"))
    reel_notes = usable_reel_style_text(project_path)
    return {
        "files": files,
        "character_sheet_images": sheet_files,
        "reel_style_ready": bool(reel_notes),
        "reel_style_preview": (reel_notes or "")[:MAX_TEXT_CHARS],
    }


def _project_files(project_path: Path) -> list[dict[str, Any]]:
    items = []
    for name in PROJECT_FILES:
        path = project_path / name
        items.append({"path": name, "exists": path.is_file()})
    return items


def _tree(base: Path, current: Path) -> list[dict[str, Any]]:
    entries = []
    if not current.is_dir():
        return entries
    for path in sorted(current.iterdir(), key=lambda item: (item.is_file(), item.name.lower())):
        relative = str(path.relative_to(base)).replace("\\", "/")
        if path.is_dir():
            entries.append({"name": path.name, "path": relative, "kind": "dir", "children": _tree(base, path)})
        else:
            entries.append({"name": path.name, "path": relative, "kind": "file"})
    return entries


def _list_outputs(outputs: Path) -> list[str]:
    if not outputs.is_dir():
        return []
    return [path.name for path in sorted(outputs.iterdir()) if path.is_file()]


def _preview(path: Path) -> str:
    try:
        text = read_text(path)
    except (OSError, ValidationError, PipelineError):
        return ""
    return text[:MAX_TEXT_CHARS]


def _read_mapping(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        if path.suffix.lower() == ".json":
            data = read_json(path)
        else:
            data = read_yaml(path)
    except (OSError, ValidationError, PipelineError):
        return {}
    return data if isinstance(data, dict) else {}


def _safe_report(loader) -> dict[str, Any]:
    try:
        report = loader()
    except Exception as exc:
        return {"ready": False, "error": str(exc), "missing": []}
    return report if isinstance(report, dict) else {"ready": False, "missing": []}
