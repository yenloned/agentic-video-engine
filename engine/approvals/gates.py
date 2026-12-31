"""Structured approval gates stored in the episode manifest."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ApprovalError, ValidationError
from engine.io_utils import read_json, read_yaml
from engine.schemas.manifest import DECISIONS, GATES, utc_now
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
        if not _manual_spend_allowed(episode_path, credits):
            if not credits.get("estimate_reliable") or credits.get("estimated") is None:
                raise ApprovalError(
                    "Cannot approve spending until a reliable credit estimate is stored."
                )

    manifest["approvals"][gate] = {
        "approved": True,
        "approved_at": utc_now(),
        "approved_by": approved_by,
        "note": note,
        "decision": "APPROVE",
    }
    _append_approval_log(manifest, gate, "APPROVE", note, approved_by)

    if gate == "script":
        transition(manifest, "SCRIPT_APPROVED")
    elif gate == "preflight" and current == "SCRIPT_APPROVED":
        transition(manifest, "PREFLIGHT_APPROVED")
    elif gate == "final":
        transition(manifest, "COMPLETED")
    return manifest


def reject_gate(
    manifest: dict[str, Any],
    gate: str,
    *,
    decision: str,
    note: str | None = None,
    rejected_by: str = "human",
    episode_path: Path | None = None,
) -> dict[str, Any]:
    if gate not in GATES:
        raise ValidationError(f"Unknown approval gate: {gate}")
    decision = str(decision or "").strip().upper()
    if decision not in {"REJECT", "REQUEST_REVISION"}:
        raise ValidationError("decision must be REJECT or REQUEST_REVISION.")
    if not str(note or "").strip():
        raise ApprovalError("A rejection or revision needs a recorded feedback note.")

    current = manifest["state"]
    if gate == "script" and current not in {"DRAFT", "AWAITING_MANUAL_INPUT", "SCRIPT_APPROVED"}:
        raise ApprovalError("Script rejection is only valid before paid production starts.")
    if gate == "assets" and current not in {"REVIEW_REQUIRED", "FINAL_REVIEW"}:
        raise ApprovalError("Asset rejection requires REVIEW_REQUIRED or FINAL_REVIEW.")
    if gate == "final" and current != "FINAL_REVIEW":
        raise ApprovalError("Final rejection requires FINAL_REVIEW.")

    manifest["approvals"][gate] = {
        "approved": False,
        "approved_at": None,
        "approved_by": rejected_by,
        "note": note,
        "decision": decision,
        "decided_at": utc_now(),
    }
    _append_approval_log(manifest, gate, decision, note, rejected_by)

    if gate == "script" and current in {"SCRIPT_APPROVED", "AWAITING_MANUAL_INPUT"}:
        transition(manifest, "DRAFT")
    elif gate == "assets" and current == "FINAL_REVIEW":
        transition(manifest, "REVIEW_REQUIRED")
    elif gate == "final":
        transition(manifest, "REVIEW_REQUIRED")
    if episode_path is not None:
        manifest["ready_for_human_review"] = False
    return manifest


def _manual_spend_allowed(episode_path: Path | None, credits: dict[str, Any]) -> bool:
    if episode_path is None:
        return False
    project_yaml = episode_path.parent.parent / "project.yaml"
    if not project_yaml.is_file():
        return False
    config = read_yaml(project_yaml)
    generation = config.get("generation") if isinstance(config, dict) else {}
    mode = str((generation or {}).get("mode") or "cli").strip() or "cli"
    return mode == "manual" and str(credits.get("estimate_source") or "") == "manual_website"


def _append_approval_log(
    manifest: dict[str, Any],
    gate: str,
    decision: str,
    note: str | None,
    actor: str,
) -> None:
    log = manifest.setdefault("approval_log", [])
    log.append(
        {
            "approval_id": f"{gate}-{len(log) + 1:03d}",
            "gate": gate,
            "decision": decision,
            "timestamp": utc_now(),
            "feedback": note,
            "actor": actor,
            "artifact_version": manifest.get("script_version") if gate == "script" else None,
        }
    )
    if decision not in DECISIONS:
        raise ValidationError(f"Unknown approval decision: {decision}")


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
