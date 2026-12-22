"""Gate third-party Cursor model calls against the Other Models usage pool."""

from __future__ import annotations

from typing import Any

from engine.credits.cursor_usage import THRESHOLD_PERCENT, read_cursor_usage, utc_now
from engine.errors import ApprovalError, ValidationError

DECISION_CURSOR = "A"
DECISION_MANUAL = "B"

KNOWN_OVER_QUESTION = (
    "A. Let Cursor run this step using the named model.\n"
    "B. Do it manually in Claude. Give me the complete copy-paste prompt."
)
UNKNOWN_BATCH_QUESTION = (
    "Usage is UNKNOWN. UNKNOWN is not below 50%.\n"
    "A. Authorize a bounded Cursor batch for this episode: one Claude draft, "
    "one GPT review, and at most one Claude revision plus one GPT re-review. "
    "This call limit is not a token or spending cap.\n"
    "B. Stop and give me the complete standalone Claude prompt. "
    "Resume validation and review when I paste back the result."
)
BATCH_SLOTS = (
    "claude_draft",
    "gpt_review",
    "claude_revision",
    "gpt_rereview",
)


def project_usage(usage: dict[str, Any], estimate_percent: float | None) -> dict[str, Any]:
    if usage.get("status") != "KNOWN" or usage.get("percent_used") is None:
        return {
            "status": "UNKNOWN",
            "projected_percent": None,
            "below_threshold": False,
            "detail": usage.get("detail") or "Usage is unknown. UNKNOWN is not below 50%.",
        }
    if estimate_percent is None:
        return {
            "status": "UNKNOWN",
            "projected_percent": None,
            "below_threshold": False,
            "detail": "The next call impact cannot be determined reliably.",
        }
    projected = float(usage["percent_used"]) + float(estimate_percent)
    return {
        "status": "KNOWN",
        "projected_percent": projected,
        "below_threshold": projected <= THRESHOLD_PERCENT,
        "detail": "Projected usage is current percent plus the reliable estimate.",
    }


def model_family(model: str) -> str | None:
    name = model.strip().lower()
    if "claude" in name:
        return "claude"
    if "gpt" in name:
        return "gpt"
    return None


def new_unknown_batch(episode_id: str) -> dict[str, Any]:
    return {
        "episode_id": episode_id,
        "status": "approved",
        "approved_at": utc_now(),
        "call_limit_is_token_or_spend_cap": False,
        "remaining": {slot: 1 for slot in BATCH_SLOTS},
        "used": [],
    }


def matching_batch_slot(batch: dict[str, Any] | None, *, model: str, task: str) -> str | None:
    if not batch or batch.get("status") != "approved":
        return None
    remaining = batch.get("remaining") or {}
    family = model_family(model)
    if family == "claude" and task in {"write", "revise"}:
        if int(remaining.get("claude_draft") or 0) > 0:
            return "claude_draft"
        if task == "revise" and int(remaining.get("claude_revision") or 0) > 0:
            return "claude_revision"
        return None
    if family == "gpt" and task == "review":
        if int(remaining.get("gpt_review") or 0) > 0:
            return "gpt_review"
        if int(remaining.get("gpt_rereview") or 0) > 0:
            return "gpt_rereview"
    return None


def consume_batch_slot(batch: dict[str, Any], slot: str, *, model: str, task: str) -> dict[str, Any]:
    remaining = dict(batch.get("remaining") or {})
    left = int(remaining.get(slot) or 0)
    if left <= 0:
        raise ApprovalError("The approved batch has no remaining slot for this call.")
    remaining[slot] = left - 1
    used = list(batch.get("used") or [])
    used.append({"slot": slot, "model": model, "task": task, "at": utc_now()})
    return {**batch, "remaining": remaining, "used": used}


def evaluate_model_gate(
    *,
    model: str,
    task: str,
    revision: str,
    episode_id: str,
    usage: dict[str, Any] | None = None,
    estimate_percent: float | None = None,
    decision: str | None = None,
    approval: dict[str, Any] | None = None,
    batch: dict[str, Any] | None = None,
) -> dict[str, Any]:
    usage = usage or read_cursor_usage()
    projection = project_usage(usage, estimate_percent)
    current = usage.get("percent_used")
    usage_unknown = usage.get("status") != "KNOWN" or usage.get("percent_used") is None
    over_now = (
        not usage_unknown and current is not None and float(current) > THRESHOLD_PERCENT
    )
    crosses = (
        projection.get("status") == "KNOWN"
        and projection.get("projected_percent") is not None
        and float(projection["projected_percent"]) > THRESHOLD_PERCENT
    )
    impact_unknown = (not usage_unknown) and projection.get("status") != "KNOWN"
    known_gate = bool(over_now or crosses or impact_unknown)
    slot = matching_batch_slot(batch, model=model, task=task)
    unknown_needs_ask = usage_unknown and slot is None
    pause = bool(known_gate or unknown_needs_ask)

    result = {
        "pause": pause,
        "route": "pause" if pause else "cursor",
        "model": model,
        "task": task,
        "revision": revision,
        "episode_id": episode_id,
        "usage": usage,
        "projection": projection,
        "estimate_percent": estimate_percent,
        "unknown_is_below_threshold": False,
        "call_limit_is_token_or_spend_cap": False,
        "batch_slot": slot,
        "question": KNOWN_OVER_QUESTION if known_gate else UNKNOWN_BATCH_QUESTION,
        "model_calls": 0,
    }
    if usage_unknown:
        result["usage_note"] = "UNKNOWN is not below 50%."

    if decision is not None:
        decision = decision.strip().upper()
        if decision == DECISION_MANUAL:
            result["route"] = "manual"
            result["pause"] = True
            return result

    if not pause:
        result["route"] = "cursor"
        return result

    if decision is None:
        result["route"] = "ask"
        return result
    if decision != DECISION_CURSOR:
        raise ValidationError("Decision must be A or B.")

    if usage_unknown and not known_gate:
        result["route"] = "cursor"
        result["pause"] = False
        result["batch"] = new_unknown_batch(episode_id)
        result["batch_slot"] = matching_batch_slot(result["batch"], model=model, task=task)
        if result["batch_slot"] is None:
            raise ApprovalError(
                "The bounded batch covers only Claude draft or revision and GPT review."
            )
        return result

    _assert_approval_scope(
        approval,
        model=model,
        task=task,
        revision=revision,
        episode_id=episode_id,
    )
    result["route"] = "cursor"
    result["pause"] = False
    result["approval"] = approval
    return result


def _assert_approval_scope(
    approval: dict[str, Any] | None,
    *,
    model: str,
    task: str,
    revision: str,
    episode_id: str,
) -> None:
    if not approval:
        raise ApprovalError("Cursor cannot run this gated step without a scoped approval.")
    expected = {
        "model": model,
        "task": task,
        "revision": revision,
        "episode_id": episode_id,
    }
    for key, value in expected.items():
        if str(approval.get(key) or "") != str(value):
            raise ApprovalError(
                f"Approval scope does not cover {key}={value}. "
                "A applies only to the named task, revision, and model."
            )
    limit = approval.get("limit", 1)
    used = approval.get("used", 0)
    if not isinstance(limit, int) or not isinstance(used, int) or used >= limit:
        raise ApprovalError("The approved batch limit has already been used.")
