"""Public story-QA fixtures. These stay generic and contain no private series data."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


def valid_story_packet() -> dict[str, Any]:
    return {
        "intentional_absurdity": False,
        "absurdity_rules": [],
        "objects": [
            {
                "id": "staff-badge",
                "kind": "badge",
                "label": "the only staff badge",
                "owner": "ada",
                "location": "ada-coat",
                "state": "held",
                "properties": {"opens": "office-door"},
                "audience_identity_established": True,
                "identity_facts": ["the only staff badge"],
            },
            {
                "id": "office-door",
                "kind": "door",
                "label": "office door",
                "owner": "",
                "location": "office-entrance",
                "state": "open",
                "properties": {"leads_to": "outside"},
                "audience_identity_established": True,
            },
        ],
        "characters": [
            {"id": "ada", "location": "office-entrance", "knows": ["only-badge-in-coat"]},
            {"id": "ben", "location": "office-entrance", "knows": ["only-badge-in-coat"]},
        ],
        "events": [
            {
                "shot_id": "shot-001",
                "order": 1,
                "location": "office-entrance",
                "character_locations": {"ada": "office-entrance", "ben": "office-entrance"},
                "character_moves": [],
                "object_states": {
                    "staff-badge": {"location": "ada-coat", "state": "held", "owner": "ada"},
                    "office-door": {"location": "office-entrance", "state": "open", "owner": ""},
                },
                "transitions": [],
                "actions": [
                    {
                        "id": "ada-pockets-badge",
                        "actor": "ada",
                        "effect": "only-badge-in-coat",
                        "uses_knowledge": [],
                    }
                ],
                "knowledge_gained": [
                    {"character_id": "ada", "fact": "only-badge-in-coat"},
                    {"character_id": "ben", "fact": "only-badge-in-coat"},
                ],
                "audience_sees": ["only-badge-in-coat", "staff-badge", "office-door"],
                "audience_hears": ["only-badge-in-coat"],
            },
            {
                "shot_id": "shot-002",
                "order": 2,
                "location": "outside",
                "character_locations": {"ada": "outside", "ben": "outside"},
                "character_moves": [
                    {"character_id": "ada", "from": "office-entrance", "to": "outside"},
                    {"character_id": "ben", "from": "office-entrance", "to": "outside"},
                ],
                "object_states": {
                    "staff-badge": {"location": "inside-coat", "state": "left-behind", "owner": "ada"},
                    "office-door": {"location": "office-entrance", "state": "closed", "owner": ""},
                },
                "transitions": [
                    {
                        "object_id": "staff-badge",
                        "from_location": "ada-coat",
                        "to_location": "inside-coat",
                        "cause": "ada leaves the coat on the chair",
                    },
                    {
                        "object_id": "office-door",
                        "from_location": "office-entrance",
                        "to_location": "office-entrance",
                        "cause": "the door swings shut",
                    },
                ],
                "actions": [
                    {
                        "id": "ada-pats-pockets",
                        "actor": "ada",
                        "effect": "coat-left-inside",
                        "uses_knowledge": ["only-badge-in-coat"],
                    }
                ],
                "knowledge_gained": [],
                "audience_sees": ["coat-left-inside", "only-badge-in-coat"],
                "audience_hears": ["coat-left-inside"],
            },
            {
                "shot_id": "shot-003",
                "order": 3,
                "location": "outside",
                "character_locations": {"ada": "outside", "ben": "outside"},
                "character_moves": [],
                "object_states": {
                    "staff-badge": {"location": "inside-coat", "state": "left-behind", "owner": "ada"},
                    "office-door": {"location": "office-entrance", "state": "closed", "owner": ""},
                },
                "transitions": [],
                "actions": [
                    {
                        "id": "ben-points",
                        "actor": "ben",
                        "effect": "both-see-coat",
                        "uses_knowledge": ["only-badge-in-coat"],
                    }
                ],
                "knowledge_gained": [],
                "audience_sees": ["both-see-coat", "coat-left-inside"],
                "audience_hears": [],
            },
        ],
        "causal_claims": [
            {
                "id": "coat-left-with-badge",
                "cause_action": "ada-pockets-badge",
                "effect": "only-badge-in-coat",
                "demonstrated_in_shot": "shot-001",
            }
        ],
        "payoff": {"shot_id": "shot-003", "depends_on": ["only-badge-in-coat", "coat-left-inside"]},
    }


def valid_story_storyboard() -> dict[str, Any]:
    return {
        "episode_id": "ep01",
        "timing_status": "estimated",
        "target_duration_seconds": 18,
        "shots": [
            {
                "id": "shot-001",
                "order": 1,
                "duration_seconds": 6,
                "beat": "Ada puts the only staff badge into her coat.",
                "visible_action": "Ada puts the only staff badge into the coat on the chair. Ben watches.",
                "spoken_text": "The only staff badge is in the coat.",
                "image_prompt": "Two original people at an office door. One coat, one badge.",
                "video_prompt": "Ada puts the only staff badge into the coat.",
                "narration": "The only staff badge is in the coat.",
            },
            {
                "id": "shot-002",
                "order": 2,
                "duration_seconds": 6,
                "beat": "They leave. The door swings shut. The coat stays inside.",
                "visible_action": (
                    "They step outside. The door swings shut. "
                    "The coat with the only staff badge stays on the chair."
                ),
                "spoken_text": "Ada pats empty pockets.",
                "image_prompt": "The closed door. The coat is visible inside.",
                "video_prompt": "The door swings shut. Ada pats empty pockets.",
                "narration": "Ada pats empty pockets.",
            },
            {
                "id": "shot-003",
                "order": 3,
                "duration_seconds": 6,
                "beat": "Ben points at the coat through the window.",
                "visible_action": "Ben points at the coat. Ada stares at it.",
                "spoken_text": "",
                "image_prompt": "Ben points at the coat inside.",
                "video_prompt": "Ben points. Ada stares.",
                "narration": "",
            },
        ],
        "captions": [{"start": 0.0, "end": 3.0, "text": "The only staff badge is in the coat."}],
    }


def unidentified_similar_objects_packet(kind: str = "badge") -> dict[str, Any]:
    packet = valid_story_packet()
    packet["objects"] = [
        {
            "id": f"{kind}-a",
            "kind": kind,
            "label": kind,
            "owner": "ada",
            "location": "pocket",
            "state": "held",
            "properties": {},
            "audience_identity_established": False,
        },
        {
            "id": f"{kind}-b",
            "kind": kind,
            "label": kind,
            "owner": "",
            "location": "table",
            "state": "visible",
            "properties": {},
            "audience_identity_established": False,
        },
        {
            "id": f"{kind}-c",
            "kind": kind,
            "label": kind,
            "owner": "",
            "location": "counter",
            "state": "visible",
            "properties": {},
            "audience_identity_established": False,
        },
    ]
    return packet


def impossible_transition_packet() -> dict[str, Any]:
    packet = valid_story_packet()
    packet["events"][1]["object_states"]["staff-badge"]["location"] = "car"
    packet["events"][1]["transitions"] = []
    return packet


def broken_causality_packet() -> dict[str, Any]:
    packet = valid_story_packet()
    packet["causal_claims"] = [
        {
            "id": "claimed-worsening",
            "cause_action": "ada-pockets-badge",
            "effect": "gate-will-not-open",
            "demonstrated_in_shot": "shot-002",
        }
    ]
    return packet


def unsupported_payoff_packet() -> dict[str, Any]:
    packet = valid_story_packet()
    packet["payoff"] = {"shot_id": "shot-003", "depends_on": ["secret-alarm-code"]}
    return packet


def knowledge_contradiction_packet() -> dict[str, Any]:
    packet = valid_story_packet()
    packet["events"][2]["actions"][0]["uses_knowledge"] = ["alarm-code"]
    return packet


def intentional_absurdity_packet() -> dict[str, Any]:
    return {
        "intentional_absurdity": True,
        "absurdity_rules": ["umbrella-opens-on-lie"],
        "objects": [
            {
                "id": "umbrella",
                "kind": "clothing",
                "label": "trick umbrella",
                "owner": "ada",
                "location": "ada-hand",
                "state": "closed",
                "properties": {"rule": "opens when someone lies"},
                "audience_identity_established": True,
                "identity_facts": ["umbrella-opens-on-lie"],
            }
        ],
        "characters": [{"id": "ada", "location": "room", "knows": ["umbrella-opens-on-lie"]}],
        "events": [
            {
                "shot_id": "shot-001",
                "order": 1,
                "location": "room",
                "character_locations": {"ada": "room"},
                "character_moves": [],
                "object_states": {"umbrella": {"location": "ada-hand", "state": "closed", "owner": "ada"}},
                "transitions": [],
                "actions": [
                    {
                        "id": "show-rule",
                        "actor": "ada",
                        "effect": "umbrella-opens-on-lie",
                        "uses_knowledge": [],
                    }
                ],
                "knowledge_gained": [{"character_id": "ada", "fact": "umbrella-opens-on-lie"}],
                "audience_sees": ["umbrella-opens-on-lie"],
                "audience_hears": ["umbrella-opens-on-lie"],
            },
            {
                "shot_id": "shot-002",
                "order": 2,
                "location": "room",
                "character_locations": {"ada": "room"},
                "character_moves": [],
                "object_states": {"umbrella": {"location": "ada-hand", "state": "open", "owner": "ada"}},
                "transitions": [
                    {
                        "object_id": "umbrella",
                        "from_location": "ada-hand",
                        "to_location": "ada-hand",
                        "cause": "ada says she is fine and the umbrella opens",
                    }
                ],
                "actions": [
                    {
                        "id": "lie",
                        "actor": "ada",
                        "effect": "umbrella-opens",
                        "uses_knowledge": ["umbrella-opens-on-lie"],
                    }
                ],
                "knowledge_gained": [],
                "audience_sees": ["umbrella-opens", "umbrella-opens-on-lie"],
                "audience_hears": ["I am fine."],
            },
        ],
        "causal_claims": [
            {
                "id": "lie-opens-umbrella",
                "cause_action": "lie",
                "effect": "umbrella-opens",
                "demonstrated_in_shot": "shot-002",
            }
        ],
        "payoff": {"shot_id": "shot-002", "depends_on": ["umbrella-opens-on-lie"]},
    }


def intentional_absurdity_storyboard() -> dict[str, Any]:
    return {
        "episode_id": "ep01",
        "timing_status": "estimated",
        "shots": [
            {
                "id": "shot-001",
                "order": 1,
                "duration_seconds": 6,
                "beat": "The cartoon rule is shown: the umbrella opens when someone lies.",
                "visible_action": "A sign and a practice lie make the umbrella twitch open.",
                "spoken_text": "If you lie, the umbrella opens.",
                "image_prompt": "An original cartoon umbrella twitches.",
                "video_prompt": "The umbrella twitches when the lie is spoken.",
                "narration": "If you lie, the umbrella opens.",
            },
            {
                "id": "shot-002",
                "order": 2,
                "duration_seconds": 6,
                "beat": "Ada says she is fine. The umbrella opens and bumps her.",
                "visible_action": "Ada says she is fine. The umbrella opens.",
                "spoken_text": "I am fine.",
                "image_prompt": "The umbrella opens over Ada.",
                "video_prompt": "The umbrella pops open.",
                "narration": "I am fine.",
            },
        ],
        "captions": [{"start": 0.0, "end": 2.0, "text": "If you lie, the umbrella opens."}],
    }


def weak_punchline_storyboard() -> dict[str, Any]:
    return {
        "episode_id": "ep01",
        "timing_status": "estimated",
        "target_duration_seconds": 18,
        "shots": [
            {
                "id": "shot-001",
                "order": 1,
                "duration_seconds": 6,
                "beat": "Two people sit with tea.",
                "visible_action": "They sit and hold cups.",
                "spoken_text": "The tea is warm.",
                "image_prompt": "Two original people with tea.",
                "video_prompt": "They sit.",
                "narration": "The tea is warm.",
            },
            {
                "id": "shot-002",
                "order": 2,
                "duration_seconds": 6,
                "beat": "Two people sit with tea.",
                "visible_action": "They sit and hold cups.",
                "spoken_text": "The tea is warm.",
                "image_prompt": "Two original people with tea.",
                "video_prompt": "They sit.",
                "narration": "The tea is warm.",
            },
            {
                "id": "shot-003",
                "order": 3,
                "duration_seconds": 6,
                "beat": "Two people sit with tea.",
                "visible_action": "They sit and hold cups.",
                "spoken_text": "",
                "image_prompt": "Two original people with tea.",
                "video_prompt": "They sit.",
                "narration": "",
            },
        ],
        "captions": [{"start": 0.0, "end": 2.0, "text": "The tea is warm."}],
    }


def weak_punchline_packet() -> dict[str, Any]:
    packet = valid_story_packet()
    packet["objects"] = [
        {
            "id": "tea-cup",
            "kind": "food",
            "label": "tea",
            "owner": "ada",
            "location": "table",
            "state": "warm",
            "properties": {"contents": "tea"},
            "audience_identity_established": True,
        }
    ]
    for event in packet["events"]:
        event["location"] = "table"
        event["character_locations"] = {"ada": "table", "ben": "table"}
        event["object_states"] = {"tea-cup": {"location": "table", "state": "warm", "owner": "ada"}}
        event["transitions"] = []
        event["character_moves"] = []
        event["knowledge_gained"] = []
        event["audience_sees"] = ["tea-warm"]
        event["audience_hears"] = ["The tea is warm."]
        event["actions"] = [
            {
                "id": f"{event['shot_id']}-sit",
                "actor": "ada",
                "effect": "tea-warm",
                "uses_knowledge": [],
            }
        ]
    packet["causal_claims"] = [
        {
            "id": "sit-with-tea",
            "cause_action": "shot-001-sit",
            "effect": "tea-warm",
            "demonstrated_in_shot": "shot-001",
        }
    ]
    packet["payoff"] = {"shot_id": "shot-003", "depends_on": ["tea-warm"]}
    packet["characters"] = [
        {"id": "ada", "location": "table", "knows": []},
        {"id": "ben", "location": "table", "knows": []},
    ]
    return packet


def incomplete_draft_storyboard() -> dict[str, Any]:
    """A draft whose ending depends on unidentified similar objects."""
    return {
        "episode_id": "ep01",
        "timing_status": "estimated",
        "target_duration_seconds": 18,
        "shots": [
            {
                "id": "shot-001",
                "order": 1,
                "duration_seconds": 6,
                "beat": "Two similar parcels sit on a table. Nobody labels them.",
                "visible_action": "Ada looks at two unmarked parcels.",
                "spoken_text": "Which one is ours?",
                "image_prompt": "Two unmarked parcels on a table.",
                "video_prompt": "Ada looks at the parcels.",
                "narration": "Which one is ours?",
            },
            {
                "id": "shot-002",
                "order": 2,
                "duration_seconds": 6,
                "beat": "Ben takes one parcel and leaves.",
                "visible_action": "Ben picks up a parcel and walks out.",
                "spoken_text": "This one.",
                "image_prompt": "Ben leaves with a parcel.",
                "video_prompt": "Ben picks up a parcel and leaves.",
                "narration": "This one.",
            },
            {
                "id": "shot-003",
                "order": 3,
                "duration_seconds": 6,
                "beat": "Ada stares at the remaining parcel.",
                "visible_action": "Ada stares at the leftover parcel.",
                "spoken_text": "",
                "image_prompt": "Ada stares at one parcel.",
                "video_prompt": "Hold on Ada staring.",
                "narration": "",
            },
        ],
        "captions": [{"start": 0.0, "end": 2.0, "text": "Which one is ours?"}],
    }


def clone(data: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(data)
