"""Read Cursor third-party model usage from a supported snapshot only."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from engine.errors import ValidationError
from engine.io_utils import read_json, write_json
from engine.paths import cache_dir, workspace_dir

THRESHOLD_PERCENT = 50.0
POOL_NAME = "other_models"
SNAPSHOT_NAME = "cursor-usage.json"


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def unknown_usage(*, source: str, detail: str, checked_at: str | None = None) -> dict[str, Any]:
    return {
        "status": "UNKNOWN",
        "pool": POOL_NAME,
        "percent_used": None,
        "source": source,
        "detail": detail,
        "checked_at": checked_at or utc_now(),
        "plan_type": None,
    }


def evaluate_usage_snapshot(snapshot: dict[str, Any] | None, *, source: str) -> dict[str, Any]:
    checked_at = utc_now()
    if not isinstance(snapshot, dict):
        return unknown_usage(
            source=source,
            detail="No supported Cursor usage snapshot is available.",
            checked_at=checked_at,
        )

    pool = str(snapshot.get("pool") or POOL_NAME)
    if pool not in {POOL_NAME, "third_party", "other-models"}:
        return unknown_usage(
            source=source,
            detail="The snapshot is not the third-party Other Models pool.",
            checked_at=checked_at,
        )

    plan_type = str(snapshot.get("plan_type") or "percent")
    percent = snapshot.get("percent_used")
    if plan_type == "prepaid":
        budget = snapshot.get("period_budget")
        spent = snapshot.get("period_spent")
        if not isinstance(budget, (int, float)) or budget <= 0:
            return unknown_usage(
                source=source,
                detail="Prepaid usage needs an explicitly configured period budget.",
                checked_at=checked_at,
            )
        if not isinstance(spent, (int, float)) or spent < 0:
            return unknown_usage(
                source=source,
                detail="Prepaid usage is missing period_spent.",
                checked_at=checked_at,
            )
        percent = (float(spent) / float(budget)) * 100.0
    elif snapshot.get("remaining_balance") is not None and percent is None:
        return unknown_usage(
            source=source,
            detail="A remaining balance alone is not a usage percentage.",
            checked_at=checked_at,
        )

    if not isinstance(percent, (int, float)):
        return unknown_usage(
            source=source,
            detail="The usage snapshot does not contain a reliable percent_used value.",
            checked_at=checked_at,
        )

    return {
        "status": "KNOWN",
        "pool": POOL_NAME,
        "percent_used": float(percent),
        "source": source,
        "detail": "Usage percent was read from a supported snapshot.",
        "checked_at": str(snapshot.get("checked_at") or checked_at),
        "plan_type": plan_type,
    }


def read_cursor_usage(
    *,
    snapshot: dict[str, Any] | None = None,
    snapshot_path: Path | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    if snapshot is not None:
        return evaluate_usage_snapshot(snapshot, source="injected_snapshot")

    path = snapshot_path or (cache_dir(root) / SNAPSHOT_NAME)
    if path.is_file():
        try:
            data = read_json(path)
        except Exception:
            return unknown_usage(
                source=str(path),
                detail="The local usage snapshot could not be read.",
            )
        return evaluate_usage_snapshot(data if isinstance(data, dict) else None, source=str(path))

    return unknown_usage(
        source="none",
        detail=(
            "No supported Cursor usage source is accessible. "
            "Individual accounts have no public usage API in this environment, "
            "and authenticated dashboard pages are not scraped."
        ),
    )


def write_usage_snapshot(
    percent_used: float,
    *,
    root: Path | None = None,
    source: str = "user_reported",
    plan_type: str = "percent",
) -> dict[str, Any]:
    if not workspace_dir(root).is_dir():
        raise ValidationError("Create the private workspace with agentic-video init before recording usage.")
    if not isinstance(percent_used, (int, float)) or isinstance(percent_used, bool):
        raise ValidationError("percent_used must be a number.")
    value = float(percent_used)
    if value < 0 or value > 1000:
        raise ValidationError("percent_used must be between 0 and 1000.")
    snapshot = {
        "pool": POOL_NAME,
        "plan_type": plan_type,
        "percent_used": value,
        "checked_at": utc_now(),
        "source": source,
        "note": (
            "User-reported Other Models consumed share from Cursor Settings or the usage dashboard. "
            "No account token is stored."
        ),
    }
    path = cache_dir(root) / SNAPSHOT_NAME
    write_json(path, snapshot)
    result = evaluate_usage_snapshot(snapshot, source=str(path))
    result["written"] = str(path)
    return result
