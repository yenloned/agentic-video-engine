from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.errors import ApprovalError, ValidationError
from engine.io_utils import write_json
from engine.pipeline.narration import assert_single_narrator, tts_payload, tts_text
from engine.schemas.storyboard import validate_storyboard
from engine.state.manifest_store import load_manifest
from tests.helpers import PASSING_REVIEW, make_ready_project
from tests.test_storyboard_timing import valid_three_shot_plan

SINGLE_NARRATOR_PROJECT = {"generation": {"narration_mode": "single_narrator"}}
SINGLE_NARRATOR = {
    "language": "en",
    "style": "dry",
    "voice_id": "voice-one",
    "voice_count": 1,
    "reads_all_dialogue": True,
    "separate_character_voices": False,
}


def test_single_narrator_rejects_second_voice() -> None:
    storyboard = valid_three_shot_plan()
    storyboard["shots"][0]["voice_id"] = "voice-two"
    with pytest.raises(ValidationError, match="second voice"):
        assert_single_narrator(SINGLE_NARRATOR_PROJECT, SINGLE_NARRATOR, storyboard)

    narrator = dict(SINGLE_NARRATOR)
    narrator["separate_character_voices"] = True
    with pytest.raises(ValidationError, match="Separate character voices"):
        assert_single_narrator(SINGLE_NARRATOR_PROJECT, narrator, valid_three_shot_plan())


def test_tts_payload_excludes_labels_and_stage_directions() -> None:
    raw = "NARRATOR: The door is locked.\n[pause]\nCourier: I have the key.\n(He waits.)"
    assert tts_text(raw) == "The door is locked.\nI have the key."
    payload = tts_payload(
        {
            "narration": "旁白：今晚食咩？",
            "spoken_text": "今晚食咩？\n（停一停）\n你話事。",
        },
        SINGLE_NARRATOR,
    )
    assert payload is not None
    assert payload["prompt"] == "今晚食咩？\n你話事。"
    assert "旁白" not in payload["prompt"]
    assert "停一停" not in payload["prompt"]
    assert payload["voice_id"] == "voice-one"


def test_review_record_and_human_approval_are_both_required(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    manifest = load_manifest(episode)
    (episode / "review.json").unlink()
    with pytest.raises(ApprovalError, match="review.json"):
        approve_gate(manifest, "script", episode_path=episode)
    assert load_manifest(episode)["state"] == "DRAFT"
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False

    write_json(episode / "review.json", PASSING_REVIEW)
    still_draft = load_manifest(episode)
    assert still_draft["state"] == "DRAFT"
    assert still_draft["approvals"]["script"]["approved"] is False

    approve_gate(still_draft, "script", episode_path=episode)
    assert still_draft["state"] == "SCRIPT_APPROVED"


def test_revise_escalation_or_payoff_blocks_advancement(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    review = {
        **PASSING_REVIEW,
        "checks": {
            **PASSING_REVIEW["checks"],
            "escalation": {
                "verdict": "REVISE",
                "evidence": "The second beat repeats the same question and changes nothing.",
            },
        },
    }
    write_json(episode / "review.json", review)
    manifest = load_manifest(episode)
    with pytest.raises(ApprovalError, match="REVISE"):
        approve_gate(manifest, "script", episode_path=episode)
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False

    review["checks"]["escalation"]["verdict"] = "PASS"
    review["checks"]["payoff"] = {
        "verdict": "REVISE",
        "evidence": "The ending restates the setup and does not use the planted detail.",
    }
    write_json(episode / "review.json", review)
    with pytest.raises(ApprovalError, match="REVISE"):
        approve_gate(load_manifest(episode), "script", episode_path=episode)


def test_structural_checks_alone_do_not_approve_a_draft(repo: Path) -> None:
    _project, episode = make_ready_project(repo)
    validate_storyboard(valid_three_shot_plan())
    manifest = load_manifest(episode)
    assert manifest["state"] == "DRAFT"
    assert manifest["approvals"]["script"]["approved"] is False
    (episode / "review.json").unlink()
    with pytest.raises(ApprovalError, match="review.json"):
        approve_gate(manifest, "script", episode_path=episode)
    assert load_manifest(episode)["state"] == "DRAFT"
