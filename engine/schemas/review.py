"""Editorial review records. These store human-facing verdicts; they do not judge humour."""

from __future__ import annotations

from typing import Any

from engine.errors import ValidationError

REQUIRED_CHECKS = ("escalation", "causality", "payoff", "performance", "delivery")
ALLOWED_VERDICTS = {"PASS", "REVISE", "NEEDS HUMAN REVIEW"}
BLOCKING_CHECKS = ("escalation", "payoff")


def validate_review_record(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Review record must be a JSON object.")
    checks = data.get("checks")
    if not isinstance(checks, dict):
        raise ValidationError("Review record must include checks.")
    for name in REQUIRED_CHECKS:
        item = checks.get(name)
        if not isinstance(item, dict):
            raise ValidationError(f"Review record is missing check '{name}'.")
        verdict = str(item.get("verdict") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        if verdict not in ALLOWED_VERDICTS:
            raise ValidationError(f"Review check '{name}' has an invalid verdict.")
        if not evidence:
            raise ValidationError(f"Review check '{name}' needs evidence.")
    return data


def review_blocks_advancement(data: dict[str, Any]) -> str | None:
    checks = data.get("checks") or {}
    for name in BLOCKING_CHECKS:
        verdict = str((checks.get(name) or {}).get("verdict") or "")
        if verdict == "REVISE":
            return name
    return None
