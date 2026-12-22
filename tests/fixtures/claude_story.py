"""Sanitized Claude JSON fixtures. No private series data."""

from __future__ import annotations

from typing import Any


def valid_response(*, request_id: str, mode: str = "NEW_EPISODE", base_revision: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": "1",
        "request_id": request_id,
        "mode": mode,
        "base_revision": base_revision,
        "title": "Badge stays in the coat",
        "pov_character_id": "mira",
        "target_runtime_seconds": 18,
        "timing_status": "estimated",
        "story_signature": {
            "situation": "leaving the office",
            "premise": "the only badge stays in a coat left inside",
            "pov_goal_or_assumption": "Mira thinks the badge is with her",
            "conflict": "the door closes with the coat inside",
            "escalation_mechanism": "empty pockets after the door shuts",
            "payoff": "Ken points at the coat through the window",
        },
        "shots": [
            {
                "id": "shot-001",
                "order": 1,
                "start_seconds": 0.0,
                "end_seconds": 6.0,
                "beat": "Ken points out the only staff badge. Mira puts it in the coat.",
                "visible_action": "Ken points at the badge. Mira puts it into the coat on the chair.",
                "spoken_lines": [
                    {"role": "narrator", "text": "The only staff badge is in the coat."}
                ],
                "silence": "0.3s",
                "image_prompt": "Two original people at an office door. One coat, one badge.",
                "video_prompt": "Mira puts the only staff badge into the coat.",
            },
            {
                "id": "shot-002",
                "order": 2,
                "start_seconds": 6.0,
                "end_seconds": 12.0,
                "beat": "They leave. The door shuts. The coat stays inside.",
                "visible_action": "They step outside. The door swings shut. The coat stays on the chair.",
                "spoken_lines": [{"role": "mira", "text": "Wait, where is the badge?"}],
                "silence": "0.4s",
                "image_prompt": "The closed door. The coat is visible inside.",
                "video_prompt": "The door swings shut. Mira pats empty pockets.",
            },
            {
                "id": "shot-003",
                "order": 3,
                "start_seconds": 12.0,
                "end_seconds": 18.0,
                "beat": "Ken points at the coat through the window.",
                "visible_action": "Ken points at the coat. Mira stares at it.",
                "spoken_lines": [],
                "silence": "hold the last look",
                "image_prompt": "Ken points at the coat inside.",
                "video_prompt": "Ken points. Mira stares.",
            },
        ],
        "story_checks": {
            "action_triggers": [
                {"shot_id": "shot-002", "trigger": "the door shuts with the coat inside"}
            ],
            "knowledge_paths": [
                {
                    "fact": "coat-left-inside",
                    "learned_by": "mira",
                    "evidence_shot": "shot-002",
                }
            ],
            "payoff_shot": "shot-003",
            "payoff_setup": "the coat with the only badge stays visible inside",
            "closest_ledger_overlap": "none",
        },
    }
