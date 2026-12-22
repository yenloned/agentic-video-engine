from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.cli import main
from engine.episodes import create_episode
from engine.errors import ApprovalError
from engine.io_utils import write_json
from engine.pipeline.generate import plan_episode
from engine.pipeline.readiness import (
    check_episode_readiness,
    check_project_customization,
    episode_needs_writing,
)
from engine.projects import create_project
from engine.state.manifest_store import load_manifest
from tests.fakes import FakeProvider
from tests.helpers import PASSING_REVIEW, make_ready_project


def test_fresh_project_is_not_ready(repo: Path) -> None:
    project = create_project("demo", repo)
    report = check_project_customization(project, root=repo)
    assert report["ready"] is False
    factors = {item["factor"] for item in report["missing"]}
    assert "characters" in factors
    assert "art_style" in factors
    assert "storytelling" in factors
    assert "narrator" in factors


def test_placeholder_episode_check_prints_claude_prompt(repo: Path, capsys) -> None:
    create_project("demo", repo)
    create_episode("demo", "ep01", root=repo)
    episode = repo / "workspace" / "projects" / "demo" / "episodes" / "ep01"
    assert episode_needs_writing(episode) is True
    assert main(["episode", "check", "--project", "demo", "--episode", "ep01"]) == 2
    output = capsys.readouterr().out
    assert "CLAUDE HANDOFF PROMPT" in output
    assert "DRAFT" in output
    assert "Paste this prompt into Claude" in output
    assert (episode / "handoff" / "write-v001-prompt.md").is_file()
    assert load_manifest(episode)["state"] == "AWAITING_MANUAL_INPUT"


def test_placeholder_episode_blocks_plan(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    create_episode("demo", "ep02", root=repo)
    report = check_episode_readiness(project, project / "episodes" / "ep02", root=repo)
    assert report["ready"] is False
    factors = {item["factor"] for item in report["missing"]}
    assert "script" in factors
    assert "storyboard" in factors

    episode_path = project / "episodes" / "ep02"
    write_json(episode_path / "review.json", PASSING_REVIEW)
    manifest = load_manifest(episode_path)
    with pytest.raises(ApprovalError):
        approve_gate(manifest, "script", episode_path=episode_path)
    with pytest.raises(ApprovalError):
        plan_episode(project, project / "episodes" / "ep02", FakeProvider())


def test_customized_episode_is_ready(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    report = check_episode_readiness(project, episode, root=repo)
    assert report["ready"] is True
    assert report["missing"] == []
