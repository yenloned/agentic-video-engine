"""Episode generation manifest helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from engine.errors import ValidationError

STATES = (
    "DRAFT",
    "AWAITING_MANUAL_INPUT",
    "SCRIPT_APPROVED",
    "PREFLIGHT_APPROVED",
    "GENERATING",
    "REVIEW_REQUIRED",
    "ASSEMBLING",
    "FINAL_REVIEW",
    "COMPLETED",
    "FAILED",
)

GATES = ("script", "preflight", "assets", "final")
DECISIONS = ("APPROVE", "REJECT", "REQUEST_REVISION")
STAGE_STATUS = {
    "DRAFT": ("STORY_DEVELOPMENT", "READY"),
    "AWAITING_MANUAL_INPUT": ("STORY_DEVELOPMENT", "WAITING_FOR_HUMAN"),
    "SCRIPT_APPROVED": ("VISUAL_PLANNING", "READY"),
    "PREFLIGHT_APPROVED": ("IMAGE_GENERATION", "READY"),
    "GENERATING": ("VIDEO_GENERATION", "RUNNING"),
    "REVIEW_REQUIRED": ("VIDEO_REVIEW", "WAITING_FOR_APPROVAL"),
    "ASSEMBLING": ("ASSEMBLY", "RUNNING"),
    "FINAL_REVIEW": ("FINAL_REVIEW", "WAITING_FOR_APPROVAL"),
    "COMPLETED": ("COMPLETED", "DONE"),
    "FAILED": ("FAILED", "FAILED"),
}


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def empty_approvals() -> dict[str, Any]:
    return {
        gate: {
            "approved": False,
            "approved_at": None,
            "approved_by": None,
            "note": None,
        }
        for gate in GATES
    }


def new_manifest(
    *,
    project_id: str,
    episode_id: str,
    script_version: int = 1,
    storyboard_version: int = 1,
) -> dict[str, Any]:
    now = utc_now()
    return {
        "episode_id": episode_id,
        "project_id": project_id,
        "state": "DRAFT",
        "script_version": script_version,
        "storyboard_version": storyboard_version,
        "generation": {
            "image_model": "",
            "video_model": "",
            "audio_model": "",
            "parameters": {},
        },
        "jobs": [],
        "assets": {"shots": {}, "narration": {"versions": {}, "selected_version": None}},
        "approvals": empty_approvals(),
        "stage": "STORY_DEVELOPMENT",
        "status": "READY",
        "approval_log": [],
        "retry_counts": {},
        "credits": {
            "estimated": None,
            "estimate_source": None,
            "estimate_reliable": False,
            "confirmed_spent": 0,
            "budget": None,
        },
        "pending_regeneration": None,
        "errors": [],
        "assembly": {
            "output_path": None,
            "validated": False,
        },
        "timestamps": {
            "created_at": now,
            "updated_at": now,
        },
    }


def validate_manifest(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Manifest must be a JSON object.")
    required = (
        "episode_id",
        "project_id",
        "state",
        "script_version",
        "storyboard_version",
        "generation",
        "jobs",
        "assets",
        "approvals",
        "retry_counts",
        "credits",
        "errors",
        "timestamps",
    )
    for key in required:
        if key not in data:
            raise ValidationError(f"Manifest is missing '{key}'.")
    if data["state"] not in STATES:
        raise ValidationError(f"Unknown episode state: {data['state']}")
    approvals = data["approvals"]
    if not isinstance(approvals, dict):
        raise ValidationError("approvals must be a mapping.")
    for gate in GATES:
        if gate not in approvals:
            raise ValidationError(f"Manifest approvals missing gate '{gate}'.")
    data.setdefault("approval_log", [])
    apply_stage_status(data)
    return data


def apply_stage_status(manifest: dict[str, Any]) -> dict[str, Any]:
    stage, status = STAGE_STATUS.get(str(manifest.get("state") or ""), ("FAILED", "FAILED"))
    script_decision = (manifest.get("approvals") or {}).get("script", {}).get("decision")
    if manifest.get("state") == "DRAFT" and script_decision == "REQUEST_REVISION":
        status = "WAITING_FOR_HUMAN"
    if manifest.get("state") == "DRAFT" and manifest.get("ready_for_human_review"):
        stage, status = "STORY_APPROVAL", "WAITING_FOR_APPROVAL"
    manifest["stage"] = stage
    manifest["status"] = status
    return manifest
