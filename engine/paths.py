"""Repository and private workspace path resolution."""

from __future__ import annotations

import os
import re
from pathlib import Path

from engine.errors import PrivacyError, ValidationError

PROJECT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
EPISODE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
SHOT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")


def repo_root() -> Path:
    override = os.environ.get("AGENTIC_VIDEO_ROOT")
    if override:
        root = Path(override).expanduser().resolve()
        if not root.exists():
            raise ValidationError(f"AGENTIC_VIDEO_ROOT does not exist: {root}")
        return root

    here = Path.cwd().resolve()
    for candidate in [here, *here.parents]:
        marker = candidate / "pyproject.toml"
        if marker.is_file() and (candidate / "engine").is_dir():
            return candidate
    raise ValidationError(
        "Could not find the repository root. Run this command from the cloned "
        "agentic-video-pipeline directory, or set AGENTIC_VIDEO_ROOT."
    )


def workspace_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "workspace"


def projects_dir(root: Path | None = None) -> Path:
    return workspace_dir(root) / "projects"


def cache_dir(root: Path | None = None) -> Path:
    return workspace_dir(root) / "cache"


def temporary_dir(root: Path | None = None) -> Path:
    return workspace_dir(root) / "temporary"


def templates_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "templates" / "default-project"


def ensure_workspace(root: Path | None = None) -> Path:
    base = workspace_dir(root)
    for path in (base, projects_dir(root), cache_dir(root), temporary_dir(root)):
        path.mkdir(parents=True, exist_ok=True)
    return base


def validate_project_name(name: str) -> str:
    cleaned = name.strip()
    if not PROJECT_NAME_RE.fullmatch(cleaned):
        raise ValidationError(
            "Project name must be 2-63 characters, start with a letter or digit, "
            "and use only lowercase letters, digits, hyphens, or underscores."
        )
    return cleaned


def validate_episode_id(episode_id: str) -> str:
    cleaned = episode_id.strip()
    if not EPISODE_ID_RE.fullmatch(cleaned):
        raise ValidationError(
            "Episode ID must start with a letter or digit and use only lowercase "
            "letters, digits, hyphens, or underscores."
        )
    return cleaned


def validate_shot_id(shot_id: str) -> str:
    cleaned = shot_id.strip()
    if not SHOT_ID_RE.fullmatch(cleaned):
        raise ValidationError(f"Invalid shot ID: {shot_id}")
    return cleaned


def project_dir(name: str, root: Path | None = None) -> Path:
    project_name = validate_project_name(name)
    path = (projects_dir(root) / project_name).resolve()
    projects_root = projects_dir(root).resolve()
    if path != projects_root and projects_root not in path.parents:
        raise PrivacyError("Refusing to create a project outside workspace/projects/.")
    return path


def episode_dir(project_name: str, episode_id: str, root: Path | None = None) -> Path:
    return project_dir(project_name, root) / "episodes" / validate_episode_id(episode_id)


def assert_private_path(path: Path, root: Path | None = None) -> Path:
    resolved = path.resolve()
    workspace = workspace_dir(root).resolve()
    if workspace not in resolved.parents and resolved != workspace:
        raise PrivacyError(f"Path is outside the private workspace: {resolved}")
    return resolved
