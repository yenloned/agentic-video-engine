"""Private creative project initialization."""

from __future__ import annotations

import shutil
from pathlib import Path

from engine.errors import PrivacyError, ValidationError
from engine.io_utils import write_yaml
from engine.paths import (
    assert_private_path,
    ensure_workspace,
    project_dir,
    projects_dir,
    repo_root,
    templates_dir,
    validate_project_name,
)
from engine.privacy import assert_workspace_ignored, git_check_ignore
from engine.schemas.project import validate_project_files

TEMPLATE_MAP = {
    "project.example.yaml": "project.yaml",
    "characters.example.yaml": "characters.yaml",
    "art-style.example.md": "art-style.md",
    "storytelling.example.md": "storytelling.md",
    "narrator.example.yaml": "narrator.yaml",
}

OPTIONAL_TEMPLATE_MAP = {
    "script.example.md": "script.example.md",
    "storyboard.example.json": "storyboard.example.json",
    "character-bible.example.md": "character-bible.md",
    "narrator-bible.example.md": "narrator-bible.md",
    "scriptwriting-rules.example.md": "scriptwriting-rules.md",
    "quality-checklist.example.md": "quality-checklist.md",
    "production-guidelines.example.md": "production-guidelines.md",
    "branding.example.md": "branding.md",
    "references.example.md": "references/README.md",
    "reel-style.example.md": "references/reel-style.md",
}

ASSET_DIRS = (
    "references",
    "references/character-sheets",
    "episodes",
    "outputs",
)


def list_projects(root: Path | None = None) -> list[str]:
    ensure_workspace(root)
    base = projects_dir(root)
    names = []
    for path in sorted(base.iterdir()):
        if path.is_dir() and (path / "project.yaml").is_file():
            names.append(path.name)
    return names


def create_project(name: str, root: Path | None = None) -> Path:
    repo = root or repo_root()
    project_name = validate_project_name(name)
    ensure_workspace(repo)
    assert_workspace_ignored(repo)

    destination = project_dir(project_name, repo)
    if destination.exists():
        raise ValidationError(f"Project already exists: {project_name}")

    templates = templates_dir(repo)
    if not templates.is_dir():
        raise ValidationError(f"Public templates not found: {templates}")

    destination.mkdir(parents=True, exist_ok=False)
    assert_private_path(destination, repo)

    for folder in ASSET_DIRS:
        (destination / folder).mkdir(parents=True, exist_ok=True)

    for source_name, dest_name in TEMPLATE_MAP.items():
        source = templates / source_name
        if not source.is_file():
            raise ValidationError(f"Missing public template: {source_name}")
        shutil.copyfile(source, destination / dest_name)

    for source_name, dest_name in OPTIONAL_TEMPLATE_MAP.items():
        source = templates / source_name
        if source.is_file():
            shutil.copyfile(source, destination / dest_name)

    config_path = destination / "project.yaml"
    config_text = config_path.read_text(encoding="utf-8")
    config_path.write_text(
        config_text.replace("PROJECT_NAME_PLACEHOLDER", project_name),
        encoding="utf-8",
    )

    write_yaml(
        destination / "private-settings.yaml",
        {
            "project_id": project_name,
            "created_from": "templates/default-project",
            "git_tracked": False,
        },
    )

    validate_project_files(destination)
    ignored = git_check_ignore(destination, repo)
    if not ignored:
        raise PrivacyError(
            f"Project directory is not Git-ignored: {destination}. "
            "Refusing to leave private creative files unprotected."
        )
    return destination
