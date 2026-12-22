"""Episode state machine."""

from __future__ import annotations

from typing import Any

from engine.errors import StateError
from engine.schemas.manifest import STATES

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"SCRIPT_APPROVED", "AWAITING_MANUAL_INPUT", "FAILED"},
    "AWAITING_MANUAL_INPUT": {"DRAFT", "FAILED"},
    "SCRIPT_APPROVED": {"PREFLIGHT_APPROVED", "DRAFT", "FAILED"},
    "PREFLIGHT_APPROVED": {"GENERATING", "SCRIPT_APPROVED", "FAILED"},
    "GENERATING": {"REVIEW_REQUIRED", "FAILED"},
    "REVIEW_REQUIRED": {"ASSEMBLING", "GENERATING", "FAILED"},
    "ASSEMBLING": {"FINAL_REVIEW", "FAILED"},
    "FINAL_REVIEW": {"COMPLETED", "REVIEW_REQUIRED", "GENERATING", "FAILED"},
    "COMPLETED": {"GENERATING", "FINAL_REVIEW"},
    "FAILED": {"GENERATING", "DRAFT", "REVIEW_REQUIRED"},
}


def transition(manifest: dict[str, Any], new_state: str) -> dict[str, Any]:
    if new_state not in STATES:
        raise StateError(f"Unknown state: {new_state}")
    current = manifest["state"]
    if new_state == current:
        return manifest
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if new_state not in allowed:
        raise StateError(f"Cannot move episode from {current} to {new_state}.")
    manifest["state"] = new_state
    return manifest
