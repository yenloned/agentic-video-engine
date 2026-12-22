"""Storyboard validation."""

from __future__ import annotations

from typing import Any

from engine.errors import ValidationError
from engine.paths import validate_shot_id


def validate_storyboard(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Storyboard must be a JSON object.")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValidationError("Storyboard must include a non-empty shots list.")

    seen_ids: set[str] = set()
    seen_orders: set[int] = set()
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValidationError(f"Shot #{index + 1} must be an object.")
        shot_id = validate_shot_id(str(shot.get("id", "")))
        if shot_id in seen_ids:
            raise ValidationError(f"Duplicate shot id: {shot_id}")
        seen_ids.add(shot_id)
        order = shot.get("order")
        if not isinstance(order, int) or order < 1:
            raise ValidationError(f"Shot {shot_id} needs a positive integer order.")
        if order in seen_orders:
            raise ValidationError(f"Duplicate shot order: {order}")
        seen_orders.add(order)
        duration = shot.get("duration_seconds")
        if not isinstance(duration, (int, float)) or duration <= 0:
            raise ValidationError(f"Shot {shot_id} needs duration_seconds > 0.")
        if not str(shot.get("video_prompt") or shot.get("image_prompt") or "").strip():
            raise ValidationError(f"Shot {shot_id} needs an image_prompt or video_prompt.")

    captions = data.get("captions", [])
    if captions is None:
        captions = []
    if not isinstance(captions, list):
        raise ValidationError("captions must be a list.")
    for index, caption in enumerate(captions):
        if not isinstance(caption, dict):
            raise ValidationError(f"Caption #{index + 1} must be an object.")
        start = caption.get("start")
        end = caption.get("end")
        text = str(caption.get("text") or "").strip()
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            raise ValidationError(f"Caption #{index + 1} needs numeric start and end.")
        if end <= start:
            raise ValidationError(f"Caption #{index + 1} end must be greater than start.")
        if not text:
            raise ValidationError(f"Caption #{index + 1} needs text.")
    data["captions"] = captions
    data["shots"] = sorted(shots, key=lambda item: item["order"])
    return data
