"""Versioned JSON contract for an external Claude story response."""

from __future__ import annotations

import json
from typing import Any

from engine.errors import ValidationError
from engine.paths import validate_shot_id

SCHEMA_VERSION = "1"
MODES = {"NEW_EPISODE", "REVISE_EPISODE"}
SIGNATURE_FIELDS = (
    "situation",
    "premise",
    "pov_goal_or_assumption",
    "conflict",
    "escalation_mechanism",
    "payoff",
)
REQUIRED_TOP_LEVEL = (
    "schema_version",
    "request_id",
    "mode",
    "base_revision",
    "title",
    "pov_character_id",
    "target_runtime_seconds",
    "timing_status",
    "story_signature",
    "shots",
    "story_checks",
)


def parse_claude_story_response(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if not stripped:
        raise ValidationError("Claude response is empty.")
    if stripped.startswith("```") or "```" in stripped:
        raise ValidationError("Claude response must be one JSON object with no Markdown fences.")
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Claude response is not valid JSON: {exc}") from exc
    return validate_claude_story_response(data)


def validate_claude_story_response(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValidationError("Claude response must be a JSON object.")
    extra = sorted(set(data) - set(REQUIRED_TOP_LEVEL) - {"story_logic"})
    if extra:
        raise ValidationError("Claude response has unsupported fields: " + ", ".join(extra) + ".")
    for key in REQUIRED_TOP_LEVEL:
        if key not in data:
            raise ValidationError(f"Claude response is missing '{key}'.")
    if str(data.get("schema_version") or "") != SCHEMA_VERSION:
        raise ValidationError(f"schema_version must be {SCHEMA_VERSION}.")
    if not str(data.get("request_id") or "").strip():
        raise ValidationError("request_id is required.")
    mode = str(data.get("mode") or "")
    if mode not in MODES:
        raise ValidationError("mode must be NEW_EPISODE or REVISE_EPISODE.")
    if mode == "NEW_EPISODE" and data.get("base_revision") not in {None, ""}:
        raise ValidationError("base_revision must be null for NEW_EPISODE.")
    if mode == "REVISE_EPISODE" and not str(data.get("base_revision") or "").strip():
        raise ValidationError("base_revision is required for REVISE_EPISODE.")
    if not str(data.get("title") or "").strip():
        raise ValidationError("title is required.")
    if not str(data.get("pov_character_id") or "").strip():
        raise ValidationError("pov_character_id is required.")
    runtime = data.get("target_runtime_seconds")
    if not isinstance(runtime, (int, float)) or runtime <= 0:
        raise ValidationError("target_runtime_seconds must be a positive number.")
    if str(data.get("timing_status") or "") != "estimated":
        raise ValidationError("timing_status must be estimated.")
    _validate_signature(data.get("story_signature"))
    _validate_shots(data.get("shots"), float(runtime))
    _validate_story_checks(data.get("story_checks"))
    if "approval_status" in data or "human_approved" in data or "state" in data:
        raise ValidationError("Claude must not set approval status or production state.")
    return data


def _validate_signature(value: Any) -> None:
    if not isinstance(value, dict):
        raise ValidationError("story_signature must be an object.")
    for field in SIGNATURE_FIELDS:
        if not str(value.get(field) or "").strip():
            raise ValidationError(f"story_signature.{field} is required.")


def _validate_shots(shots: Any, runtime: float) -> None:
    if not isinstance(shots, list) or not shots:
        raise ValidationError("shots must be a non-empty list.")
    seen_ids: set[str] = set()
    previous_end = 0.0
    for index, shot in enumerate(shots, start=1):
        if not isinstance(shot, dict):
            raise ValidationError(f"Shot #{index} must be an object.")
        shot_id = validate_shot_id(str(shot.get("id") or f"shot-{index:03d}"))
        if shot_id in seen_ids:
            raise ValidationError(f"Duplicate shot id: {shot_id}")
        seen_ids.add(shot_id)
        order = shot.get("order")
        if order != index:
            raise ValidationError(f"Shot {shot_id} order must be {index}.")
        for key in ("start_seconds", "end_seconds"):
            if not isinstance(shot.get(key), (int, float)):
                raise ValidationError(f"Shot {shot_id} needs numeric {key}.")
        start = float(shot["start_seconds"])
        end = float(shot["end_seconds"])
        if end <= start:
            raise ValidationError(f"Shot {shot_id} end_seconds must be greater than start_seconds.")
        if start < previous_end:
            raise ValidationError(f"Shot {shot_id} overlaps the previous shot.")
        if end > runtime:
            raise ValidationError(f"Shot {shot_id} timing is outside target_runtime_seconds.")
        previous_end = end
        for key in ("beat", "visible_action", "image_prompt", "video_prompt"):
            if not str(shot.get(key) or "").strip():
                raise ValidationError(f"Shot {shot_id} is missing '{key}'.")
        if "spoken_lines" not in shot or not isinstance(shot.get("spoken_lines"), list):
            raise ValidationError(f"Shot {shot_id} needs a spoken_lines array.")
        if "silence" not in shot:
            raise ValidationError(f"Shot {shot_id} is missing 'silence'.")
        for line_index, line in enumerate(shot["spoken_lines"], start=1):
            if not isinstance(line, dict):
                raise ValidationError(f"Shot {shot_id} spoken line #{line_index} must be an object.")
            if not str(line.get("role") or "").strip():
                raise ValidationError(f"Shot {shot_id} spoken line #{line_index} needs a role.")
            if not str(line.get("text") or "").strip():
                raise ValidationError(
                    f"Shot {shot_id} spoken line #{line_index} needs exact text. "
                    "Use an empty spoken_lines array for a silent shot."
                )


def _validate_story_checks(value: Any) -> None:
    if not isinstance(value, dict):
        raise ValidationError("story_checks must be an object.")
    for key in ("action_triggers", "knowledge_paths", "payoff_shot", "payoff_setup", "closest_ledger_overlap"):
        if key not in value:
            raise ValidationError(f"story_checks is missing '{key}'.")
    if not isinstance(value.get("action_triggers"), list):
        raise ValidationError("story_checks.action_triggers must be a list.")
    if not isinstance(value.get("knowledge_paths"), list):
        raise ValidationError("story_checks.knowledge_paths must be a list.")
    if not str(value.get("payoff_shot") or "").strip():
        raise ValidationError("story_checks.payoff_shot is required.")
    if not str(value.get("payoff_setup") or "").strip():
        raise ValidationError("story_checks.payoff_setup is required.")
