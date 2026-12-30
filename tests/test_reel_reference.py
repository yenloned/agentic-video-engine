from __future__ import annotations

from pathlib import Path

import pytest

from engine.cli import main
from engine.errors import ValidationError
from engine.io_utils import read_yaml, write_text, write_yaml
from engine.pipeline.external_handoff import export_claude_prompt
from engine.pipeline.handoff import build_handoff_prompt
from engine.pipeline.readiness import check_project_customization
from engine.pipeline.reel_reference import (
    export_muse_prompt,
    import_muse_notes,
    inspect_reel_reference,
)
from engine.projects import create_project
from tests.helpers import make_ready_project
from tests.test_external_handoff import REQUIRED_TEXT, _external_project

VALID_NOTES = """# Reel style reference
source: muse
pages: @example.page

## Pages reviewed
Reviewed public reels from @example.page. Some view counts were not visible.

## Style patterns
Open on a close object, then cut to a quiet reaction. Captions stay short.

## Production needs
Plan 6 to 8 vertical shots, timestamped captions, and one narrator line per beat.

## Do not copy
Do not copy plots, lines, voices, or designs from the reference pages.

## Unverified limits
Per-reel reach for another account was not available.
"""


def _enable_reel_reference(project: Path, *, required: bool = True) -> None:
    config = read_yaml(project / "project.yaml")
    config["reel_reference"] = {
        "required": required,
        "source": "muse",
        "pages": [{"handle": "example.page", "url": "https://www.instagram.com/example.page/"}],
    }
    write_yaml(project / "project.yaml", config)


def test_default_project_does_not_need_reel_notes(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    report = inspect_reel_reference(project, root=repo)
    assert report["needed"] is False
    assert report["ready"] is True
    custom = check_project_customization(project, root=repo)
    assert custom["ready"] is True


def test_required_reel_notes_block_project_check(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _enable_reel_reference(project)
    report = check_project_customization(project, root=repo)
    assert report["ready"] is False
    factors = {item["factor"] for item in report["missing"]}
    assert "reel_style" in factors


def test_export_prompt_lists_pages_and_hides_passwords(repo: Path) -> None:
    project = create_project("reel-demo", repo)
    _enable_reel_reference(project)
    exported = export_muse_prompt(project, root=repo)
    assert exported["status"] == "AWAITING_MANUAL_INPUT"
    assert "@example.page" in exported["prompt"]
    assert "password" in exported["prompt"].lower()
    assert "Do not ask anyone to paste a password" in exported["prompt"]
    assert (project / "references" / "muse-reel-prompt.md").is_file()
    status = (project / "references" / "reel-reference-status.json").read_text(encoding="utf-8")
    assert "AWAITING_MANUAL_INPUT" in status


def test_import_writes_private_notes_and_unblocks_check(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _enable_reel_reference(project)
    export_muse_prompt(project, root=repo)
    result = import_muse_notes(project, VALID_NOTES, root=repo)
    assert result["status"] == "IMPORTED"
    assert result["approved"] is False
    notes = (project / "references" / "reel-style.md").read_text(encoding="utf-8")
    assert "Open on a close object" in notes
    assert "Replace this placeholder" not in notes
    custom = check_project_customization(project, root=repo)
    assert custom["ready"] is True


def test_import_rejects_missing_heading_and_secrets(repo: Path) -> None:
    project = create_project("reel-demo", repo)
    _enable_reel_reference(project)
    with pytest.raises(ValidationError, match="Pages reviewed"):
        import_muse_notes(project, "# Reel style reference\n\n## Style patterns\nShort cuts.\n", root=repo)
    with pytest.raises(ValidationError, match="secret"):
        import_muse_notes(project, VALID_NOTES + "\nghp_exampletokenvalue\n", root=repo)


def test_imported_notes_enter_authoring_prompts(repo: Path) -> None:
    project, episode = _external_project(repo)
    for name, text in REQUIRED_TEXT.items():
        write_text(project / name, text)
    _enable_reel_reference(project)
    import_muse_notes(project, VALID_NOTES, root=repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    assert "Imported reel-style notes" in exported["prompt"]
    assert "Open on a close object" in exported["prompt"]
    internal_project, internal_episode = make_ready_project(repo, "internal-demo")
    _enable_reel_reference(internal_project)
    import_muse_notes(internal_project, VALID_NOTES, root=repo)
    prompt = build_handoff_prompt(
        internal_project,
        internal_episode,
        task="write",
        revision="v001",
    )
    assert "references/reel-style.md" in prompt
    assert "Open on a close object" in prompt


def test_episode_check_prints_muse_prompt_before_writing(repo: Path, capsys) -> None:
    project, episode = make_ready_project(repo)
    _enable_reel_reference(project)
    write_text(
        episode / "script.md",
        "# Episode script\n\nReplace this placeholder with the approved script.\n",
    )
    assert main(["episode", "check", "--project", "demo", "--episode", "ep01"]) == 2
    output = capsys.readouterr().out
    assert "MUSE HANDOFF PROMPT" in output
    assert "CLAUDE HANDOFF PROMPT" not in output


def test_cli_reel_reference_round_trip(repo: Path, tmp_path: Path, capsys) -> None:
    assert main(["init"]) == 0
    assert main(["project", "create", "cli-reels"]) == 0
    project = repo / "workspace" / "projects" / "cli-reels"
    _enable_reel_reference(project)
    assert main(["project", "reel-reference", "cli-reels", "check"]) == 2
    output = capsys.readouterr().out
    assert "MUSE HANDOFF PROMPT" in output
    paste = tmp_path / "muse-paste.md"
    paste.write_text(VALID_NOTES, encoding="utf-8")
    assert main(["project", "reel-reference", "cli-reels", "import", "--from-file", str(paste)]) == 0
    assert main(["project", "reel-reference", "cli-reels", "check"]) == 0
