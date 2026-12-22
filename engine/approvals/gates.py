"""Structured approval gates stored in the episode manifest."""

from __future__ import annotations

from typing import Any

from engine.errors import ApprovalError, ValidationError
from engine.schemas.manifest import GATES, utc_now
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
) -> dict[str, Any]:
    if gate not in GATES:
        raise ValidationError(f"Unknown approval gate: {gate}")

    current = manifest["state"]
    if gate == "script" and current != "DRAFT":
        raise ApprovalError("Script approval is only valid while the episode is DRAFT.")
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
