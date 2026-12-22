"""Schemas for story-logic packets and independent review reports."""

from __future__ import annotations

from typing import Any

from engine.errors import ValidationError

FINDING_CATEGORIES = {
    "CONFIRMED CONTRADICTION",
    "MISSING INFORMATION",
    "PLAUSIBILITY CONCERN",
    "COMEDY WEAKNESS",
    "SUBJECTIVE CREATIVE PREFERENCE",
}
REVIEW_VERDICTS = {"PASS", "REVISE", "BLOCK"}
QA_STAGES = (
    "concept",
    "logic",
    "pov",
    "comedy",
    "continuity",
    "narration_timing",
    "human_approval",
)


def validate_logic_packet(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Story logic packet must be a JSON object.")
    objects = data.get("objects")
    events = data.get("events")
    if not isinstance(objects, list) or not objects:
        raise ValidationError("Story logic packet needs a non-empty objects list.")
    if not isinstance(events, list) or not events:
        raise ValidationError("Story logic packet needs a non-empty events list.")
    for index, item in enumerate(objects):
        if not isinstance(item, dict) or not str(item.get("id") or "").strip():
            raise ValidationError(f"Object #{index + 1} needs an id.")
        if not str(item.get("kind") or "").strip():
            raise ValidationError(f"Object '{item.get('id')}' needs a kind.")
    seen_orders: set[int] = set()
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValidationError(f"Event #{index + 1} must be an object.")
        if not str(event.get("shot_id") or "").strip():
            raise ValidationError(f"Event #{index + 1} needs a shot_id.")
        order = event.get("order")
        if not isinstance(order, int) or order < 1:
            raise ValidationError(f"Event {event.get('shot_id')} needs a positive integer order.")
        if order in seen_orders:
            raise ValidationError(f"Duplicate event order: {order}")
        seen_orders.add(order)
    payoff = data.get("payoff")
    if not isinstance(payoff, dict) or not str(payoff.get("shot_id") or "").strip():
        raise ValidationError("Story logic packet needs payoff.shot_id.")
    depends = payoff.get("depends_on")
    if not isinstance(depends, list) or not depends:
        raise ValidationError("payoff.depends_on must list the facts the ending uses.")
    data.setdefault("characters", [])
    data.setdefault("causal_claims", [])
    data.setdefault("intentional_absurdity", False)
    data.setdefault("absurdity_rules", [])
    data.setdefault("locations", [])
    return data


def validate_review_report(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Story review report must be a JSON object.")
    verdict = str(data.get("verdict") or "").strip()
    if verdict not in REVIEW_VERDICTS:
        raise ValidationError("Story review verdict must be PASS, REVISE, or BLOCK.")
    findings = data.get("findings")
    if not isinstance(findings, list):
        raise ValidationError("Story review report needs a findings list.")
    for index, finding in enumerate(findings):
        if not isinstance(finding, dict):
            raise ValidationError(f"Finding #{index + 1} must be an object.")
        category = str(finding.get("category") or "").strip()
        evidence = str(finding.get("evidence") or "").strip()
        if category not in FINDING_CATEGORIES:
            raise ValidationError(f"Finding #{index + 1} has an unknown category.")
        if not evidence:
            raise ValidationError(f"Finding #{index + 1} needs evidence.")
        severity = str(finding.get("severity") or "").strip()
        if severity not in REVIEW_VERDICTS:
            raise ValidationError(f"Finding #{index + 1} needs severity PASS, REVISE, or BLOCK.")
    return data


def finding(
    *,
    category: str,
    severity: str,
    evidence: str,
    check: str,
    shot_ids: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "category": category,
        "severity": severity,
        "check": check,
        "evidence": evidence,
        "shot_ids": shot_ids or [],
    }


def verdict_from_findings(findings: list[dict[str, Any]]) -> str:
    severities = {str(item.get("severity") or "") for item in findings}
    if "BLOCK" in severities:
        return "BLOCK"
    if "REVISE" in severities:
        return "REVISE"
    return "PASS"
