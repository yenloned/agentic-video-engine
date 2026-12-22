from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.errors import ApprovalError
from engine.io_utils import write_json, write_text
from engine.pipeline.comedy_review import review_comedy
from engine.pipeline.generate import plan_episode
from engine.pipeline.independent_review import independent_story_review
from engine.pipeline.story_logic import check_packet_coverage, validate_story_logic
from engine.pipeline.story_qa import run_story_qa
from engine.state.manifest_store import load_manifest
from tests.fakes import FakeProvider
from tests.fixtures.story_qa import (
    broken_causality_packet,
    impossible_transition_packet,
    incomplete_draft_storyboard,
    intentional_absurdity_packet,
    intentional_absurdity_storyboard,
    knowledge_contradiction_packet,
    unidentified_similar_objects_packet,
    unsupported_payoff_packet,
    valid_story_packet,
    valid_story_storyboard,
    weak_punchline_packet,
    weak_punchline_storyboard,
)
from tests.helpers import PASSING_REVIEW, make_ready_project


def _checks(findings: list[dict], check: str) -> list[dict]:
    return [item for item in findings if item.get("check") == check]


@pytest.mark.parametrize("kind", ["badge", "phone", "card", "key"])
def test_missing_object_identity_is_flagged(kind: str) -> None:
    findings = validate_story_logic(unidentified_similar_objects_packet(kind))
    identity = _checks(findings, "object_identity")
    assert identity
    assert identity[0]["category"] == "MISSING INFORMATION"
    assert kind in identity[0]["evidence"]
    review = independent_story_review(
        script="Three similar objects appear. Nobody says what they are for.",
        storyboard=valid_story_storyboard(),
        packet=unidentified_similar_objects_packet(kind),
    )
    assert review["verdict"] != "PASS"
    assert any(item["check"] == "object_identity" for item in review["findings"])
    assert review["used_writer_rationale"] is False


def test_impossible_object_transition_is_flagged() -> None:
    findings = validate_story_logic(impossible_transition_packet())
    continuity = _checks(findings, "object_continuity")
    assert continuity
    assert continuity[0]["category"] == "CONFIRMED CONTRADICTION"
    assert "without a plausible transition" in continuity[0]["evidence"]


def test_broken_causality_is_flagged() -> None:
    findings = validate_story_logic(broken_causality_packet())
    causal = _checks(findings, "causality")
    assert causal
    assert "not demonstrated" in causal[0]["evidence"]


def test_unsupported_payoff_is_rejected() -> None:
    findings = validate_story_logic(unsupported_payoff_packet())
    payoff = _checks(findings, "setup_payoff")
    assert payoff
    assert "secret-alarm-code" in payoff[0]["evidence"]
    review = independent_story_review(
        script="The ending uses a code nobody showed.",
        storyboard=valid_story_storyboard(),
        packet=unsupported_payoff_packet(),
    )
    assert review["verdict"] in {"REVISE", "BLOCK"}


def test_character_knowledge_contradiction_is_flagged() -> None:
    findings = validate_story_logic(knowledge_contradiction_packet())
    knowledge = _checks(findings, "character_knowledge")
    assert knowledge
    assert "alarm-code" in knowledge[0]["evidence"]
    assert knowledge[0]["category"] == "CONFIRMED CONTRADICTION"


def test_intentional_absurdity_is_not_automatically_rejected() -> None:
    findings = validate_story_logic(intentional_absurdity_packet())
    blocking = [item for item in findings if item["severity"] in {"BLOCK", "REVISE"}]
    assert blocking == []
    review = independent_story_review(
        script="Cartoon rule first, then the lie opens the umbrella.",
        storyboard=intentional_absurdity_storyboard(),
        packet=intentional_absurdity_packet(),
    )
    assert not any(
        item["category"] == "CONFIRMED CONTRADICTION" and "unrealistic" in item["evidence"].lower()
        for item in review["findings"]
    )
    assert review["verdict"] != "BLOCK"


def test_weak_punchline_requests_revision(tmp_path: Path) -> None:
    project = tmp_path / "comedy-project"
    project.mkdir()
    (project / "storytelling.md").write_text("Everyday comedy with a punchline.\n", encoding="utf-8")
    comedy = review_comedy(
        weak_punchline_storyboard(),
        [],
        project_path=project,
        packet=weak_punchline_packet(),
    )
    assert comedy["verdict"] == "REVISE"
    assert any(item["category"] == "COMEDY WEAKNESS" for item in comedy["findings"])
    review = independent_story_review(
        script="They sit with tea. They sit with tea. They sit.",
        storyboard=weak_punchline_storyboard(),
        packet=weak_punchline_packet(),
        project_path=project,
    )
    assert review["verdict"] == "REVISE"
    assert review["comedy"]["verdict"] == "REVISE"


def test_block_review_prevents_production(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    write_json(episode / "story-logic.json", unidentified_similar_objects_packet("badge"))
    write_json(episode / "storyboard.json", valid_story_storyboard())
    write_text(episode / "script.md", "# Draft\n\nThey leave with unidentified badges.\n")
    report = run_story_qa(project, episode)
    assert report["verdict"] == "BLOCK"
    manifest = load_manifest(episode)
    with pytest.raises(ApprovalError, match="Story QA"):
        approve_gate(manifest, "script", episode_path=episode)
    with pytest.raises(ApprovalError):
        plan_episode(project, episode, FakeProvider())
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False


def test_human_approval_still_required_after_qa_pass(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    report = run_story_qa(project, episode)
    assert report["verdict"] == "PASS"
    assert report["human_approved"] is False
    manifest = load_manifest(episode)
    assert manifest["approvals"]["script"]["approved"] is False
    with pytest.raises(ApprovalError):
        plan_episode(project, episode, FakeProvider())


def test_incomplete_draft_without_packet_cannot_pass(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    (episode / "story-logic.json").unlink()
    write_json(episode / "storyboard.json", incomplete_draft_storyboard())
    write_text(
        episode / "script.md",
        "# Draft\n\nPENDING DRAFT: the writer explains why taking one parcel is funny.\n\nThey leave.\n",
    )
    write_json(episode / "review.json", PASSING_REVIEW)
    report = run_story_qa(project, episode)
    assert report["verdict"] != "PASS"
    findings = report["review"]["findings"]
    checks = {item["check"] for item in findings if item["severity"] in {"BLOCK", "REVISE"}}
    assert "logic_packet" in checks
    assert report["review"]["used_writer_rationale"] is False
    assert report["human_approved"] is False


def test_packet_must_cover_every_storyboard_shot() -> None:
    packet = valid_story_packet()
    storyboard = valid_story_storyboard()
    storyboard["shots"].append(
        {
            "id": "shot-004",
            "order": 4,
            "duration_seconds": 4,
            "beat": "An extra beat with no declared event.",
            "visible_action": "They wait.",
            "spoken_text": "",
            "image_prompt": "Two people wait.",
            "video_prompt": "They wait.",
            "narration": "",
        }
    )
    findings = check_packet_coverage(packet, storyboard)
    continuity = _checks(findings, "continuity")
    assert continuity
    assert "shot-004" in continuity[0]["evidence"]
    review = independent_story_review(
        script="The ending is left unexplained.",
        storyboard=storyboard,
        packet=packet,
    )
    assert review["verdict"] != "PASS"


def test_public_qa_code_has_no_private_story_detectors() -> None:
    root = Path(__file__).resolve().parents[1]
    scanned = [
        root / "engine" / "pipeline" / "story_logic.py",
        root / "engine" / "pipeline" / "comedy_review.py",
        root / "engine" / "pipeline" / "independent_review.py",
        root / "engine" / "pipeline" / "story_qa.py",
        root / "tests" / "fixtures" / "story_qa.py",
    ]
    forbidden = (
        "fatone",
        "鎖匙",
        "後備",
        "阿欣",
        "makes the exit worse",
        "real key",
        "spare key",
    )
    for path in scanned:
        text = path.read_text(encoding="utf-8").lower()
        for token in forbidden:
            assert token not in text, f"{path.name} still contains {token}"


def test_valid_story_can_pass_logic() -> None:
    findings = validate_story_logic(valid_story_packet())
    blocking = [item for item in findings if item["severity"] in {"BLOCK", "REVISE"}]
    assert blocking == []
    review = independent_story_review(
        script="The only staff badge stays in the coat they left inside.",
        storyboard=valid_story_storyboard(),
        packet=valid_story_packet(),
    )
    assert review["verdict"] == "PASS"
    assert review["human_approved"] is False
