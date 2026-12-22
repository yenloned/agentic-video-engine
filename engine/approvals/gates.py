"""Structured approval gates stored in the episode manifest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ApprovalError, ValidationError
from engine.io_utils import read_json
from engine.schemas.manifest import GATES, utc_now
from engine.schemas.review import review_blocks_advancement, validate_review_record
from engine.state.machine import transition

GATE_STATE = {
    "script": ("DRAFT", "SCRIPT_APPROVED"),
    "preflight": ("SCRIPT_APPROVED", "PREFLIGHT_APPROVED"),
    "assets": ("REVIEW_REQUIRED", "REVIEW_REQUIRED"),
    "final": ("FINAL_REVIEW", "COMPLETED"),
}


def require_gate(manifest: dict[str, Any], gate: str) -> None:
    if gate not in GATES:
        raise ValidationError(f"Unknown approval gate: {gate}")
    record = manifest["approvals"][gate]
    if not record.get("approved"):
        raise ApprovalError(
            f"Gate '{gate}' is not approved. Record approval with "
            f"`agentic-video episode approve --gate {gate}`."
        )


def approve_gate(
    manifest: dict[str, Any],
    gate: str,
    *,
    approved_by: str = "human",
    note: str | None = None,
    episode_path: Path | None = None,
) -> dict[str, Any]:
    if gate not in GATES:
        raise ValidationError(f"Unknown approval gate: {gate}")

    current = manifest["state"]
    if gate == "script" and current != "DRAFT":
        raise ApprovalError("Script approval is only valid while the episode is DRAFT.")
    if gate == "script":
        _require_script_review(episode_path)
        _require_story_qa(episode_path)
    if gate == "preflight" and current not in {"SCRIPT_APPROVED", "FINAL_REVIEW", "REVIEW_REQUIRED"}:
        if current != "PREFLIGHT_APPROVED":
            raise ApprovalError(
                "Preflight approval requires SCRIPT_APPROVED, or a regeneration review state."
            )
    if gate == "assets" and current not in {"REVIEW_REQUIRED", "FINAL_REVIEW"}:
        raise ApprovalError("Asset approval requires REVIEW_REQUIRED or FINAL_REVIEW.")
    if gate == "final" and current != "FINAL_REVIEW":
        raise ApprovalError("Final approval requires FINAL_REVIEW.")

    if gate == "preflight":
        credits = manifest.get("credits") or {}
        if not credits.get("estimate_reliable") or credits.get("estimated") is None:
            raise ApprovalError(
                "Cannot approve spending until a reliable credit estimate is stored."
            )

    manifest["approvals"][gate] = {
        "approved": True,
        "approved_at": utc_now(),
        "approved_by": approved_by,
        "note": note,
    }

    if gate == "script":
        transition(manifest, "SCRIPT_APPROVED")
    elif gate == "preflight" and current == "SCRIPT_APPROVED":
        transition(manifest, "PREFLIGHT_APPROVED")
    elif gate == "final":
        transition(manifest, "COMPLETED")
    return manifest


def spending_approved(manifest: dict[str, Any]) -> bool:
    return bool(manifest["approvals"]["preflight"].get("approved"))


def _require_script_review(episode_path: Path | None) -> None:
    if episode_path is None:
        raise ApprovalError("Script approval requires the episode review record.")
    path = episode_path / "review.json"
    if not path.is_file():
        raise ApprovalError("Script approval requires review.json with editorial verdicts.")
    review = validate_review_record(read_json(path))
    blocked = review_blocks_advancement(review)
    if blocked:
        raise ApprovalError(
            f"Review check '{blocked}' is REVISE. Return the draft for revision. Do not approve it."
        )


def _require_story_qa(episode_path: Path | None) -> None:
    if episode_path is None:
        raise ApprovalError("Script approval requires story QA.")
    from engine.pipeline.story_qa import require_story_qa

    require_story_qa(episode_path.parent.parent, episode_path)
