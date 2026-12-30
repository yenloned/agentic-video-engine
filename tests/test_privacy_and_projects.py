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
    assert (path / "character-bible.md").is_file()
    assert (path / "scriptwriting-rules.md").is_file()
    assert (path / "references" / "README.md").is_file()
    assert (path / "references" / "character-sheets").is_dir()
    assert (path / "references" / "reel-style.md").is_file()
    assert not (path / "project.example.yaml").exists()
    validate_project_files(path)
    assert git_check_ignore(path, repo)
    assert "night-courier" in list_projects(repo)
    original = (repo / "templates" / "default-project" / "project.example.yaml").read_text(
        encoding="utf-8"
    )
    assert "PROJECT_NAME_PLACEHOLDER" in original


def test_public_sample_project_shows_standard_layout() -> None:
    root = Path(__file__).resolve().parents[1] / "examples" / "sample-project"
    required = (
        "README.md",
        "project.yaml",
        "characters.yaml",
        "character-bible.md",
        "art-style.md",
        "storytelling.md",
        "narrator.yaml",
        "narrator-bible.md",
        "scriptwriting-rules.md",
        "quality-checklist.md",
        "production-guidelines.md",
        "branding.md",
        "references/README.md",
        "references/character-sheets/.gitkeep",
        "references/reel-style.md",
        "episodes/ep01/script.md",
        "episodes/ep01/storyboard.json",
    )
    for relative in required:
        assert (root / relative).is_file(), relative
    text = (root / "characters.yaml").read_text(encoding="utf-8")
    assert "FaTone" not in text
    assert "Bob" not in text
    public_docs = (
        Path(__file__).resolve().parents[1] / "README.md",
        Path(__file__).resolve().parents[1] / "AGENTS.md",
        Path(__file__).resolve().parents[1] / "docs" / "getting-started.md",
        Path(__file__).resolve().parents[1] / "docs" / "customization.md",
        Path(__file__).resolve().parents[1] / "docs" / "architecture.md",
        Path(__file__).resolve().parents[1] / "docs" / "troubleshooting.md",
        Path(__file__).resolve().parents[1] / "docs" / "index.md",
        Path(__file__).resolve().parents[1] / "docs" / "muse-reel-reference.md",
        Path(__file__).resolve().parents[1] / "docs" / "dashboard.md",
        Path(__file__).resolve().parents[1] / ".cursor" / "rules" / "agent-behavior.mdc",
        Path(__file__).resolve().parents[1] / ".cursor" / "rules" / "workflow.mdc",
    )
    for path in public_docs:
        assert "examples/sample-project" in path.read_text(encoding="utf-8"), path.name


def test_cli_project_commands(repo: Path) -> None:
    assert main(["init"]) == 0
    assert main(["project", "create", "alpha-show"]) == 0
    assert main(["project", "list"]) == 0
    assert (repo / "workspace" / "projects" / "alpha-show" / "project.yaml").is_file()
