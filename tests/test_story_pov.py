from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.errors import ApprovalError, ValidationError
from engine.io_utils import read_yaml, write_json, write_text, write_yaml
from engine.pipeline.generate import plan_episode
from engine.pipeline.handoff import build_handoff_prompt
from engine.pipeline.independent_review import independent_story_review
from engine.pipeline.story_pov import check_story_pov, load_story_pov
from engine.pipeline.story_qa import run_story_qa
from engine.schemas.project import validate_project_files
from engine.state.manifest_store import load_manifest, save_manifest
from tests.fakes import FakeProvider
from tests.fixtures.story_pov import (
    lead_pov_packet,
    lead_pov_storyboard,
    misread_with_visible_clue_packet,
    narrated_thoughts_packet,
    private_counterpart_scene_packet,
    private_counterpart_storyboard,
    prop_insert_packet,
    prop_insert_storyboard,
)
from tests.helpers import PASSING_LOGIC, PASSING_REVIEW, make_ready_project

FIXED_POLICY = {"mode": "fixed", "owner": "mira"}


def _write_fixed_project(project: Path) -> None:
    config = read_yaml(project / "project.yaml")
    config["story_pov"] = {"mode": "fixed", "owner": "mira"}
    write_yaml(project / "project.yaml", config)
    write_yaml(
        project / "characters.yaml",
        {
            "characters": [
                {
                    "id": "mira",
                    "name": "Mira",
                    "role": "lead",
                    "description": "An original lead who notices the missing badge.",
                    "reference_images": [],
                },
                {
                    "id": "ken",
                    "name": "Ken",
                    "role": "counterpart",
                    "description": "An original counterpart who can start the incident.",
                    "reference_images": [],
                },
            ]
        },
    )
    (project / "creative-direction.md").write_text(
        "# Creative direction\n\nStory POV is fixed to mira. Narrator voice is separate.\n",
        encoding="utf-8",
    )


def _review(project: Path, packet: dict, storyboard: dict, script: str) -> dict:
    return independent_story_review(
        script=script,
        storyboard=storyboard,
        packet=packet,
        project_path=project,
    )


def test_fixed_pov_requires_owner_character(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    config = read_yaml(project / "project.yaml")
    config["story_pov"] = {"mode": "fixed", "owner": "missing-lead"}
    write_yaml(project / "project.yaml", config)
    with pytest.raises(ValidationError, match="story_pov.owner"):
        validate_project_files(project)


def test_lead_anchors_story_and_counterpart_can_start_and_close(tmp_path: Path) -> None:
    project = tmp_path / "series"
    project.mkdir()
    (project / "project.yaml").write_text(
        "name: series\nstory_pov:\n  mode: fixed\n  owner: mira\n",
        encoding="utf-8",
    )
    review = _review(
        project,
        lead_pov_packet(),
        lead_pov_storyboard(),
        "Ken starts the incident. Mira notices the coat. Ken gets the last line. One narrator reads both.",
    )
    assert review["verdict"] == "PASS"
    pov_blocks = [
        item
        for item in review["findings"]
        if item.get("check") == "pov" and item["severity"] in {"BLOCK", "REVISE"}
    ]
    assert pov_blocks == []
    assert review["human_approved"] is False


def test_misread_passes_when_audience_has_observable_clue(tmp_path: Path) -> None:
    project = tmp_path / "series"
    project.mkdir()
    (project / "project.yaml").write_text(
        "name: series\nstory_pov:\n  mode: fixed\n  owner: mira\n",
        encoding="utf-8",
    )
    review = _review(
        project,
        misread_with_visible_clue_packet(),
        lead_pov_storyboard(),
        "Mira thinks the parcel is empty. The scale in the same scene shows weight.",
    )
    assert review["verdict"] == "PASS"
    packet = misread_with_visible_clue_packet()
    assert packet["pov"]["beliefs"][0]["wrong"] is True
    assert "parcel-empty" not in packet["pov"]["objective_facts"]


def test_prop_insert_does_not_change_pov(tmp_path: Path) -> None:
    project = tmp_path / "series"
    project.mkdir()
    (project / "project.yaml").write_text(
        "name: series\nstory_pov:\n  mode: fixed\n  owner: mira\n",
        encoding="utf-8",
    )
    findings = check_story_pov(
        policy=FIXED_POLICY,
        packet=prop_insert_packet(),
        storyboard=prop_insert_storyboard(),
    )
    assert findings == []
    review = _review(
        project,
        prop_insert_packet(),
        prop_insert_storyboard(),
        "A close-up shows the coat the audience already saw.",
    )
    assert review["verdict"] == "PASS"


def test_narrated_private_thoughts_are_blocked(tmp_path: Path) -> None:
    project = tmp_path / "series"
    project.mkdir()
    (project / "project.yaml").write_text(
        "name: series\nstory_pov:\n  mode: fixed\n  owner: mira\n",
        encoding="utf-8",
    )
    review = _review(
        project,
        narrated_thoughts_packet(),
        lead_pov_storyboard(),
        "The narrator states Ken's private thought as fact.",
    )
    assert review["verdict"] == "BLOCK"
    assert any("private thoughts" in item["evidence"] for item in review["findings"] if item.get("check") == "pov")


def test_private_counterpart_scene_cannot_supply_payoff(tmp_path: Path) -> None:
    project = tmp_path / "series"
    project.mkdir()
    (project / "project.yaml").write_text(
        "name: series\nstory_pov:\n  mode: fixed\n  owner: mira\n",
        encoding="utf-8",
    )
    review = _review(
        project,
        private_counterpart_scene_packet(),
        private_counterpart_storyboard(),
        "A private Ken-only scene explains the ending.",
    )
    assert review["verdict"] == "BLOCK"
    assert any(item.get("check") == "pov" for item in review["findings"])


def test_episode_cannot_override_fixed_pov(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    _write_fixed_project(project)
    write_json(episode / "story-logic.json", lead_pov_packet())
    board = lead_pov_storyboard()
    board["pov_owner"] = "ken"
    write_json(episode / "storyboard.json", board)
    write_text(episode / "script.md", "# Draft\n\nKen tries to take over the episode POV.\n")
    report = run_story_qa(project, episode)
    assert report["verdict"] == "BLOCK"
    assert any(item.get("check") == "pov" for item in report["review"]["findings"])


def test_fixed_pov_workflow_does_not_fall_back_to_choosing(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    _write_fixed_project(project)
    prompt = build_handoff_prompt(project, episode, task="write", revision="v001")
    assert "Owner character id: mira" in prompt
    assert "Do not choose, rotate, or override story POV" in prompt
    assert "choose a POV" not in prompt.lower()
    write_text(episode / "brief.md", "Please choose a POV for this episode.\n")
    write_json(episode / "story-logic.json", lead_pov_packet())
    write_json(episode / "storyboard.json", lead_pov_storyboard())
    write_text(episode / "script.md", "# Draft\n\nMira notices the coat.\n")
    report = run_story_qa(project, episode)
    assert report["verdict"] == "BLOCK"
    assert any("choose or rotate POV" in item["evidence"] for item in report["review"]["findings"])


def test_failed_or_missing_review_cannot_advance(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    _write_fixed_project(project)
    write_json(episode / "story-logic.json", narrated_thoughts_packet())
    write_json(episode / "storyboard.json", lead_pov_storyboard())
    write_text(episode / "script.md", "# Draft\n\nThe narrator explains Ken's private thought.\n")
    report = run_story_qa(project, episode)
    assert report["verdict"] != "PASS"
    manifest = load_manifest(episode)
    with pytest.raises(ApprovalError, match="Story QA"):
        approve_gate(manifest, "script", episode_path=episode)
    (episode / "review.json").unlink()
    write_json(episode / "story-logic.json", lead_pov_packet())
    write_json(episode / "storyboard.json", lead_pov_storyboard())
    write_text(episode / "script.md", "# Draft\n\nMira notices the coat. Ken says the last line.\n")
    passed = run_story_qa(project, episode)
    assert passed["verdict"] == "PASS"
    with pytest.raises(ApprovalError, match="review.json"):
        approve_gate(load_manifest(episode), "script", episode_path=episode)
    write_json(episode / "review.json", PASSING_REVIEW)
    manifest = load_manifest(episode)
    approve_gate(manifest, "script", episode_path=episode)
    save_manifest(episode, manifest)
    assert load_manifest(episode)["approvals"]["script"]["approved"] is True


def test_passing_review_does_not_bypass_human_approval(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    config = read_yaml(project / "project.yaml")
    config["story_pov"] = {"mode": "fixed", "owner": "night-courier"}
    write_yaml(project / "project.yaml", config)
    packet = deepcopy(PASSING_LOGIC)
    packet["pov"] = {
        "owner": "night-courier",
        "beliefs": [],
        "audience_evidence": ["door-locked"],
        "objective_facts": ["door-locked"],
    }
    packet["events"][0]["scene_access"] = "shared"
    write_json(episode / "story-logic.json", packet)
    report = run_story_qa(project, episode)
    assert report["verdict"] == "PASS"
    assert report["human_approved"] is False
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False
    with pytest.raises(ApprovalError):
        plan_episode(project, episode, FakeProvider())


def test_public_engine_does_not_hardcode_private_pov_names() -> None:
    root = Path(__file__).resolve().parents[1]
    scanned = list((root / "engine").rglob("*.py"))
    forbidden = ("fatone", "阿欣", "mayawillbefine", "bob.figures")
    for path in scanned:
        text = path.read_text(encoding="utf-8").lower()
        for token in forbidden:
            assert token not in text, f"{path.name} contains {token}"
    assert load_story_pov(None)["mode"] == "selectable"
