from __future__ import annotations

from pathlib import Path

import pytest

from engine.credits.cursor_usage import evaluate_usage_snapshot, read_cursor_usage
from engine.errors import ApprovalError, ValidationError
from engine.pipeline.handoff import (
    build_handoff_prompt,
    mark_review_and_tests,
    resume_pasted_draft,
    start_manual_handoff,
)
from engine.pipeline.model_gate import consume_batch_slot, evaluate_model_gate, new_unknown_batch
from engine.state.manifest_store import load_manifest
from tests.helpers import PASSING_REVIEW, make_ready_project

VALID_DRAFT = """DRAFT
episode_id: ep01
revision: v001
title: Locked door
target_runtime_seconds: 12

SHOT 1
start_seconds: 0.0
end_seconds: 6.0
beat: The courier finds the door locked.
visible_action: The courier tries the handle.
spoken_text:
The door is locked.
silence: 0.5s after the line
image_prompt: An original night courier beside a locked office door.
video_prompt: The courier checks the handle and waits.

SHOT 2
start_seconds: 6.0
end_seconds: 12.0
beat: The light stays off, so nobody is coming.
visible_action: The courier looks at the dark window and stops knocking.
spoken_text:
The light stays off.
silence: hold the last look
image_prompt: The same courier looking at a dark office window.
video_prompt: The courier looks up, then stops knocking.
"""


def _usage(percent: float) -> dict:
    return evaluate_usage_snapshot(
        {"pool": "other_models", "plan_type": "percent", "percent_used": percent},
        source="injected_snapshot",
    )


def test_under_threshold_routes_to_named_model() -> None:
    gate = evaluate_model_gate(
        model="named-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=_usage(20),
        estimate_percent=5,
    )
    assert gate["pause"] is False
    assert gate["route"] == "cursor"
    assert gate["model"] == "named-writer"


def test_already_over_fifty_percent_pauses() -> None:
    gate = evaluate_model_gate(
        model="named-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=_usage(51),
        estimate_percent=1,
    )
    assert gate["pause"] is True
    assert gate["route"] == "ask"


def test_manual_choice_works_under_threshold() -> None:
    gate = evaluate_model_gate(
        model="named-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=_usage(20),
        estimate_percent=5,
        decision="B",
    )
    assert gate["route"] == "manual"
    assert gate["model_calls"] == 0


def test_crossing_fifty_percent_pauses() -> None:
    gate = evaluate_model_gate(
        model="named-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=_usage(48),
        estimate_percent=5,
    )
    assert gate["pause"] is True
    assert gate["route"] == "ask"
    assert "A. Let Cursor run this step" in gate["question"]
    assert "B. Do it manually in Claude" in gate["question"]


def test_unknown_usage_pauses() -> None:
    usage = read_cursor_usage(snapshot=None, snapshot_path=Path("missing-cursor-usage.json"))
    assert usage["status"] == "UNKNOWN"
    gate = evaluate_model_gate(
        model="claude-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=usage,
        estimate_percent=1,
    )
    assert gate["pause"] is True
    assert gate["route"] == "ask"
    assert gate["unknown_is_below_threshold"] is False
    assert "UNKNOWN is not below 50%" in gate["question"]
    assert "not a token or spending cap" in gate["question"]
    assert "one Claude draft" in gate["question"]


def test_unknown_batch_allows_in_scope_calls_without_asking() -> None:
    usage = read_cursor_usage(snapshot=None, snapshot_path=Path("missing-cursor-usage.json"))
    batch = new_unknown_batch("ep01")
    first = evaluate_model_gate(
        model="claude-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=usage,
        batch=batch,
    )
    assert first["pause"] is False
    assert first["route"] == "cursor"
    assert first["batch_slot"] == "claude_draft"
    batch = consume_batch_slot(batch, "claude_draft", model="claude-writer", task="revise")
    review = evaluate_model_gate(
        model="gpt-reviewer",
        task="review",
        revision="v002",
        episode_id="ep01",
        usage=usage,
        batch=batch,
    )
    assert review["pause"] is False
    assert review["batch_slot"] == "gpt_review"


def test_unknown_batch_asks_again_when_exceeded_or_model_changes() -> None:
    usage = read_cursor_usage(snapshot=None, snapshot_path=Path("missing-cursor-usage.json"))
    batch = new_unknown_batch("ep01")
    batch["remaining"] = {slot: 0 for slot in batch["remaining"]}
    exceeded = evaluate_model_gate(
        model="claude-writer",
        task="revise",
        revision="v003",
        episode_id="ep01",
        usage=usage,
        batch=batch,
    )
    assert exceeded["route"] == "ask"
    changed = evaluate_model_gate(
        model="gemini-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=usage,
        batch=new_unknown_batch("ep01"),
    )
    assert changed["route"] == "ask"


def test_known_fifty_percent_gate_overrides_unknown_batch() -> None:
    batch = new_unknown_batch("ep01")
    gate = evaluate_model_gate(
        model="claude-writer",
        task="revise",
        revision="v001",
        episode_id="ep01",
        usage=_usage(48),
        estimate_percent=5,
        batch=batch,
    )
    assert gate["pause"] is True
    assert gate["route"] == "ask"
    assert "A. Let Cursor run this step" in gate["question"]


def test_prepaid_remaining_balance_is_not_a_percentage() -> None:
    usage = evaluate_usage_snapshot(
        {"pool": "other_models", "plan_type": "prepaid", "remaining_balance": 12},
        source="injected_snapshot",
    )
    assert usage["status"] == "UNKNOWN"


def test_approval_scope_does_not_cover_another_task() -> None:
    with pytest.raises(ApprovalError, match="Approval scope"):
        evaluate_model_gate(
            model="named-writer",
            task="review",
            revision="v001",
            episode_id="ep01",
            usage=_usage(80),
            estimate_percent=1,
            decision="A",
            approval={
                "model": "named-writer",
                "task": "revise",
                "revision": "v001",
                "episode_id": "ep01",
                "limit": 1,
                "used": 0,
            },
        )


def test_manual_handoff_makes_zero_model_calls(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    result = start_manual_handoff(
        project,
        episode,
        task="revise",
        model="claude",
        usage=_usage(80),
        estimate_percent=2,
        findings="Keep the locked-door setup.",
    )
    manifest = load_manifest(episode)
    assert result["model_calls"] == 0
    assert result["status"] == "AWAITING_MANUAL_INPUT"
    assert manifest["state"] == "AWAITING_MANUAL_INPUT"
    assert manifest["manual_handoff"]["model_calls"] == 0
    assert "DRAFT" in result["prompt"]
    assert "## Write brief" in result["prompt"]
    assert "PENDING DRAFT" in result["prompt"]
    assert "<title>" not in result["prompt"]
    assert "Paste this prompt into Claude" in result["prompt"]
    assert (episode / "handoff" / "revise-v001-prompt.md").is_file()


def test_resume_pasted_draft_does_not_skip_review_or_tests(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    start_manual_handoff(
        project,
        episode,
        task="revise",
        model="claude",
        usage=_usage(80),
        estimate_percent=2,
    )
    previous_script = (episode / "script.md").read_text(encoding="utf-8")
    result = resume_pasted_draft(project, episode, VALID_DRAFT)
    manifest = load_manifest(episode)
    assert result["previous_revision"] == "v001"
    assert result["revision"] == "v002"
    assert result["ready_for_human_review"] is False
    assert result["needs_review"] is True
    assert result["needs_tests"] is True
    assert manifest["state"] == "DRAFT"
    assert manifest["approvals"]["script"]["approved"] is False
    assert (episode / "script.v001.md").read_text(encoding="utf-8") == previous_script
    assert not (episode / "review.json").exists()

    incomplete = mark_review_and_tests(episode, tests_passed=True)
    assert incomplete["ready_for_human_review"] is False

    ready = mark_review_and_tests(episode, review=PASSING_REVIEW, tests_passed=True)
    assert ready["ready_for_human_review"] is True
    assert ready["approved"] is False
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False


def test_invalid_pasted_draft_does_not_rewrite_story(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    start_manual_handoff(
        project,
        episode,
        task="revise",
        model="claude",
        usage=_usage(80),
        estimate_percent=2,
    )
    original = (episode / "script.md").read_text(encoding="utf-8")
    with pytest.raises(ValidationError, match="DRAFT header"):
        resume_pasted_draft(project, episode, "Please rewrite this as a poem.")
    assert (episode / "script.md").read_text(encoding="utf-8") == original
    assert load_manifest(episode)["state"] == "AWAITING_MANUAL_INPUT"


def test_speaker_labels_are_rejected_without_rewriting(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    start_manual_handoff(
        project,
        episode,
        task="revise",
        model="claude",
        usage=_usage(80),
        estimate_percent=2,
    )
    original = (episode / "script.md").read_text(encoding="utf-8")
    labelled = VALID_DRAFT.replace("The door is locked.", "NARRATOR: The door is locked.")
    with pytest.raises(ValidationError, match="speaker label"):
        resume_pasted_draft(project, episode, labelled)
    assert (episode / "script.md").read_text(encoding="utf-8") == original


def test_review_prompt_omits_writer_rationale(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    (episode / "payoff-comparison.md").write_text(
        "Writer rationale: Mechanism B is stronger.\n",
        encoding="utf-8",
    )
    prompt = build_handoff_prompt(project, episode, task="review", revision="v001")
    assert "Writer rationale" not in prompt
    assert "Do not rewrite or approve" in prompt
    assert "## Current script" in prompt
    assert "<specific line or shot>" not in prompt
