from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.episodes import create_episode
from engine.errors import CustomizationError
from engine.pipeline.generate import plan_episode
from engine.pipeline.readiness import check_episode_readiness, check_project_customization
from engine.projects import create_project
from engine.state.manifest_store import load_manifest, save_manifest
from tests.fakes import FakeProvider
from tests.helpers import make_ready_project


def test_fresh_project_is_not_ready(repo: Path) -> None:
    project = create_project("demo", repo)
    report = check_project_customization(project, root=repo)
    assert report["ready"] is False
    factors = {item["factor"] for item in report["missing"]}
    assert "characters" in factors
    assert "art_style" in factors
    assert "storytelling" in factors
    assert "narrator" in factors


def test_placeholder_episode_blocks_plan(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    create_episode("demo", "ep02", root=repo)
    report = check_episode_readiness(project, project / "episodes" / "ep02", root=repo)
    assert report["ready"] is False
    factors = {item["factor"] for item in report["missing"]}
    assert "script" in factors
    assert "storyboard" in factors

    manifest = load_manifest(project / "episodes" / "ep02")
    approve_gate(manifest, "script")
    save_manifest(project / "episodes" / "ep02", manifest)
    with pytest.raises(CustomizationError):
        plan_episode(project, project / "episodes" / "ep02", FakeProvider())


def test_customized_episode_is_ready(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    report = check_episode_readiness(project, episode, root=repo)
    assert report["ready"] is True
    assert report["missing"] == []
