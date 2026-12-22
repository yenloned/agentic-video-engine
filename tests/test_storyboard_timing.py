from __future__ import annotations

from copy import deepcopy

import pytest

from engine.errors import ValidationError
from engine.schemas.storyboard import narration_timing_verified, validate_storyboard


def _shot(shot_id: str, order: int, start: float, end: float) -> dict:
    return {
        "id": shot_id,
        "order": order,
        "start_seconds": start,
        "end_seconds": end,
        "duration_seconds": end - start,
        "image_prompt": f"Original shot {order} at a locked door.",
        "video_prompt": f"The courier checks the door in shot {order}.",
        "narration": f"Beat {order}.",
    }


def valid_three_shot_plan() -> dict:
    return {
        "episode_id": "ep01",
        "aspect_ratio": "9:16",
        "target_duration_seconds": 28,
        "timing_status": "estimated",
        "shots": [
            _shot("shot-001", 1, 0.0, 8.0),
            _shot("shot-002", 2, 8.0, 17.5),
            _shot("shot-003", 3, 17.5, 28.0),
        ],
        "captions": [{"start": 0.4, "end": 2.0, "text": "The door is locked."}],
    }


def test_valid_three_shot_timing_plan_passes() -> None:
    data = validate_storyboard(valid_three_shot_plan())
    assert len(data["shots"]) == 3
    assert data["timing_status"] == "estimated"
    assert narration_timing_verified(data) is False


def test_missing_shot_timings_fail() -> None:
    plan = valid_three_shot_plan()
    del plan["shots"][1]["start_seconds"]
    with pytest.raises(ValidationError, match="missing start_seconds or end_seconds"):
        validate_storyboard(plan)


def test_unordered_shot_timings_fail() -> None:
    plan = valid_three_shot_plan()
    plan["shots"][0]["start_seconds"] = 10.0
    plan["shots"][0]["end_seconds"] = 12.0
    with pytest.raises(ValidationError):
        validate_storyboard(plan)


def test_overlapping_shot_timings_fail() -> None:
    plan = valid_three_shot_plan()
    plan["shots"][1]["start_seconds"] = 7.0
    with pytest.raises(ValidationError, match="overlaps"):
        validate_storyboard(plan)


def test_out_of_range_shot_timings_fail() -> None:
    plan = valid_three_shot_plan()
    plan["shots"][2]["end_seconds"] = 30.0
    with pytest.raises(ValidationError, match="outside the episode duration"):
        validate_storyboard(plan)


def test_estimated_timing_is_not_verified_narration_timing() -> None:
    estimated = valid_three_shot_plan()
    verified = deepcopy(estimated)
    verified["timing_status"] = "verified_narration"
    assert narration_timing_verified(estimated) is False
    assert narration_timing_verified(verified) is True
    assert narration_timing_verified({"timing_status": "estimated"}) is False
