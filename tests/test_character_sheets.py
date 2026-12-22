from __future__ import annotations

from pathlib import Path

import pytest

from engine.errors import ApprovalError, BudgetError
from engine.io_utils import read_yaml, write_yaml
from engine.pipeline.character_sheets import (
    approve_character_sheet,
    approve_sheet_spend,
    generate_character_sheets,
    inspect_character_sheets,
    plan_character_sheets,
    request_sheet_regen,
)
from engine.pipeline.readiness import check_project_customization
from tests.fakes import FakeProvider
from tests.helpers import make_ready_project


def _require_sheets(project: Path) -> None:
    config = read_yaml(project / "project.yaml")
    config["character_references_required"] = True
    write_yaml(project / "project.yaml", config)


def test_missing_sheet_is_first_time_generation(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _require_sheets(project)
    report = inspect_character_sheets(project)
    assert report["ready"] is False
    assert report["first_time_generation"] == ["night-courier"]
    check = check_project_customization(project, root=repo)
    factors = {item["factor"] for item in check["missing"]}
    assert "character_sheet" in factors


def test_sheet_plan_requires_reliable_estimate(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _require_sheets(project)
    with pytest.raises(BudgetError, match="estimate"):
        plan_character_sheets(project, FakeProvider(reliable=False))


def test_generate_requires_spend_approval(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _require_sheets(project)
    plan_character_sheets(project, FakeProvider())
    with pytest.raises(ApprovalError, match="confirm-spend"):
        generate_character_sheets(project, FakeProvider(), execute=True, confirm_spend=False)
    with pytest.raises(ApprovalError, match="not approved"):
        generate_character_sheets(project, FakeProvider(), execute=True, confirm_spend=True)


def test_generate_saves_sheet_and_waits_for_review(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _require_sheets(project)
    plan = plan_character_sheets(project, FakeProvider())
    assert plan["estimate_reliable"] is True
    approve_sheet_spend(project)
    result = generate_character_sheets(
        project, FakeProvider(), execute=True, confirm_spend=True
    )
    sheet = Path(result["generated"][0]["path"])
    assert sheet.is_file()
    report = inspect_character_sheets(project)
    assert report["awaiting_review"] == ["night-courier"]
    assert report["ready"] is False

    approved = approve_character_sheet(project, "night-courier")
    assert approved["ready"] is True
    characters = read_yaml(project / "characters.yaml")
    assert characters["characters"][0]["character_sheet"]


def test_regen_keeps_previous_sheet_and_updates_prompt(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    _require_sheets(project)
    plan_character_sheets(project, FakeProvider())
    approve_sheet_spend(project)
    first = generate_character_sheets(
        project, FakeProvider(), execute=True, confirm_spend=True
    )
    first_path = Path(first["generated"][0]["path"])
    approve_character_sheet(project, "night-courier")

    regen = request_sheet_regen(
        project,
        "night-courier",
        note="Make the coat darker.",
        rewrite_description="An original night courier with a darker navy coat.",
    )
    assert "Make the coat darker." in regen["prompt"]
    assert first_path.is_file()
    plan_character_sheets(project, FakeProvider())
    approve_sheet_spend(project)
    second = generate_character_sheets(
        project, FakeProvider(), execute=True, confirm_spend=True
    )
    second_path = Path(second["generated"][0]["path"])
    assert second_path != first_path
    assert first_path.is_file()
    assert second_path.is_file()
    report = inspect_character_sheets(project)
    assert report["characters"][0]["status"] == "REVIEW_REQUIRED"
