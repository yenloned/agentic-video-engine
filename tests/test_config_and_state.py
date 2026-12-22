from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate, require_gate
from engine.credits.budget import assert_budget, record_estimate
from engine.episodes import create_episode
from engine.errors import ApprovalError, BudgetError, StateError, ValidationError
from engine.projects import create_project
from engine.schemas.storyboard import validate_storyboard
from engine.state.machine import transition
from engine.state.manifest_store import load_manifest, save_manifest


def test_storyboard_validation() -> None:
    with pytest.raises(ValidationError):
        validate_storyboard({"shots": []})
    data = validate_storyboard(
        {
            "shots": [
                {
                    "id": "shot-001",
                    "order": 1,
                    "duration_seconds": 2,
                    "video_prompt": "A lantern rises.",
                }
            ]
        }
    )
    assert data["shots"][0]["id"] == "shot-001"


def test_state_transitions_and_approvals(repo: Path) -> None:
    create_project("demo", repo)
    episode = create_episode("demo", "ep01", root=repo)
    manifest = load_manifest(episode)
    assert manifest["state"] == "DRAFT"
    with pytest.raises(ApprovalError):
        require_gate(manifest, "script")
    approve_gate(manifest, "script")
    assert manifest["state"] == "SCRIPT_APPROVED"
    with pytest.raises(StateError):
        transition(manifest, "COMPLETED")
    record_estimate(manifest, estimated=10, source="test", reliable=True, budget=50)
    approve_gate(manifest, "preflight")
    assert manifest["state"] == "PREFLIGHT_APPROVED"
    save_manifest(episode, manifest)
    reloaded = load_manifest(episode)
    assert reloaded["approvals"]["script"]["approved"] is True


def test_budget_blocks_unreliable_or_overspend() -> None:
    manifest = {"credits": {"estimated": None, "estimate_reliable": False, "budget": 10, "confirmed_spent": 0}}
    with pytest.raises(BudgetError):
        assert_budget(manifest)
    manifest["credits"]["estimate_reliable"] = True
    manifest["credits"]["estimated"] = 12
    with pytest.raises(BudgetError):
        assert_budget(manifest)
