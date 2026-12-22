from __future__ import annotations

from pathlib import Path

from engine.cli import main
from engine.privacy import git_check_ignore, missing_gitignore_entries
from engine.projects import create_project, list_projects
from engine.schemas.project import validate_project_files


def test_gitignore_required_entries(repo: Path) -> None:
    assert missing_gitignore_entries(repo) == []
    assert git_check_ignore(repo / "workspace" / "projects" / "secret-show", repo)


def test_project_create_is_private(repo: Path) -> None:
    path = create_project("night-courier", repo)
    assert path.is_dir()
    assert (path / "project.yaml").is_file()
    assert (path / "characters.yaml").is_file()
    assert (path / "script.example.md").is_file()
    assert (path / "storyboard.example.json").is_file()
    assert not (path / "project.example.yaml").exists()
    validate_project_files(path)
    assert git_check_ignore(path, repo)
    assert "night-courier" in list_projects(repo)
    original = (repo / "templates" / "default-project" / "project.example.yaml").read_text(
        encoding="utf-8"
    )
    assert "PROJECT_NAME_PLACEHOLDER" in original


def test_cli_project_commands(repo: Path) -> None:
    assert main(["init"]) == 0
    assert main(["project", "create", "alpha-show"]) == 0
    assert main(["project", "list"]) == 0
    assert (repo / "workspace" / "projects" / "alpha-show" / "project.yaml").is_file()
