"""Episode budget checks. Prices are never invented locally."""

from __future__ import annotations

from typing import Any

from engine.errors import BudgetError


def record_estimate(
    manifest: dict[str, Any],
    *,
    estimated: float | None,
    source: str | None,
    reliable: bool,
    budget: float,
) -> dict[str, Any]:
    manifest["credits"]["estimated"] = estimated
    manifest["credits"]["estimate_source"] = source
    manifest["credits"]["estimate_reliable"] = bool(reliable and estimated is not None)
    manifest["credits"]["budget"] = budget
    return manifest


def assert_budget(manifest: dict[str, Any], additional: float | None = None) -> None:
    credits = manifest["credits"]
    if not credits.get("estimate_reliable") or credits.get("estimated") is None:
        raise BudgetError(
            "A reliable credit estimate is unavailable. Paid generation is blocked."
        )
    estimated = float(credits["estimated"] if additional is None else additional)
    budget = credits.get("budget")
    if budget is None:
        raise BudgetError("Episode budget is not set.")
    spent = float(credits.get("confirmed_spent") or 0)
    remaining = float(budget) - spent
    if estimated > remaining:
        raise BudgetError(
            f"Estimated cost {estimated} exceeds remaining budget {remaining}."
        )


def add_confirmed_spend(manifest: dict[str, Any], amount: float | None) -> None:
    if amount is None:
        return
    current = float(manifest["credits"].get("confirmed_spent") or 0)
    manifest["credits"]["confirmed_spent"] = current + float(amount)
