"""Sanitized story-POV fixtures. No private series data."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from tests.fixtures.story_qa import valid_story_packet, valid_story_storyboard


def _with_pov(packet: dict[str, Any]) -> dict[str, Any]:
    packet["characters"] = [
        {"id": "mira", "location": "office-entrance", "knows": ["only-badge-in-coat"]},
        {"id": "ken", "location": "office-entrance", "knows": ["only-badge-in-coat"]},
    ]
    packet["pov"] = {
        "owner": "mira",
        "beliefs": [
            {
                "character_id": "mira",
                "claim": "only-badge-in-coat",
                "wrong": False,
                "shot_id": "shot-001",
            }
        ],
        "audience_evidence": ["only-badge-in-coat", "coat-left-inside", "both-see-coat"],
        "objective_facts": ["only-badge-in-coat", "coat-left-inside", "both-see-coat"],
    }
    for event in packet["events"]:
        event["scene_access"] = "shared"
        event["privileged_information"] = False
        event["narrated_private_thoughts"] = []
        for action in event.get("actions") or []:
            if action.get("actor") == "ada":
                action["actor"] = "mira"
            if action.get("actor") == "ben":
                action["actor"] = "ken"
        for gained in event.get("knowledge_gained") or []:
            if gained.get("character_id") == "ada":
                gained["character_id"] = "mira"
            if gained.get("character_id") == "ben":
                gained["character_id"] = "ken"
        locations = event.get("character_locations") or {}
        if "ada" in locations or "ben" in locations:
            event["character_locations"] = {
                "mira": locations.get("ada") or locations.get("mira"),
                "ken": locations.get("ben") or locations.get("ken"),
            }
        for move in event.get("character_moves") or []:
            if move.get("character_id") == "ada":
                move["character_id"] = "mira"
            if move.get("character_id") == "ben":
                move["character_id"] = "ken"
        for state in (event.get("object_states") or {}).values():
            if state.get("owner") == "ada":
                state["owner"] = "mira"
    packet["objects"][0]["owner"] = "mira"
    packet["events"][0]["actions"][0]["actor"] = "ken"
    packet["events"][0]["actions"][0]["id"] = "ken-points-out-badge"
    packet["causal_claims"][0]["cause_action"] = "ken-points-out-badge"
    return packet


def lead_pov_packet() -> dict[str, Any]:
    return _with_pov(valid_story_packet())


def lead_pov_storyboard() -> dict[str, Any]:
    board = valid_story_storyboard()
    board["shots"][-1]["spoken_text"] = "Ken: We left the only badge in the coat."
    board["shots"][-1]["narration"] = "Ken: We left the only badge in the coat."
    for shot in board["shots"]:
        shot["scene_access"] = "shared"
        shot["privileged_information"] = False
        shot["voice_id"] = ""
    return board


def misread_with_visible_clue_packet() -> dict[str, Any]:
    packet = lead_pov_packet()
    packet["pov"]["beliefs"] = [
        {
            "character_id": "mira",
            "claim": "parcel-empty",
            "wrong": True,
            "shot_id": "shot-001",
        }
    ]
    packet["pov"]["audience_evidence"] = ["scale-shows-weight", "only-badge-in-coat"]
    packet["pov"]["objective_facts"] = ["parcel-heavy", "only-badge-in-coat", "coat-left-inside"]
    packet["events"][0]["audience_sees"] = ["parcel-empty-guess", "scale-shows-weight", "only-badge-in-coat"]
    packet["payoff"]["depends_on"] = ["scale-shows-weight", "coat-left-inside"]
    return packet


def prop_insert_packet() -> dict[str, Any]:
    packet = lead_pov_packet()
    packet["events"][1]["scene_access"] = "insert"
    packet["events"][1]["privileged_information"] = False
    return packet


def prop_insert_storyboard() -> dict[str, Any]:
    board = lead_pov_storyboard()
    board["shots"][1]["scene_access"] = "insert"
    board["shots"][1]["privileged_information"] = False
    board["shots"][1]["beat"] = "Close-up of the coat already shown on the chair."
    return board


def narrated_thoughts_packet() -> dict[str, Any]:
    packet = lead_pov_packet()
    packet["events"][1]["narrated_private_thoughts"] = [
        {
            "character_id": "ken",
            "presented_as_fact": True,
            "thought": "ken-hid-the-badge",
        }
    ]
    return packet


def private_counterpart_scene_packet() -> dict[str, Any]:
    packet = lead_pov_packet()
    packet["events"][1]["scene_access"] = "other_private"
    packet["events"][1]["audience_sees"] = ["ken-hid-the-badge"]
    packet["events"][1]["audience_hears"] = []
    packet["events"][2]["audience_sees"] = ["mira-confused"]
    packet["payoff"] = {"shot_id": "shot-003", "depends_on": ["ken-hid-the-badge"]}
    return packet


def private_counterpart_storyboard() -> dict[str, Any]:
    board = lead_pov_storyboard()
    board["shots"][1]["scene_access"] = "other_private"
    board["shots"][1]["beat"] = "Ken alone decides to hide the badge. Mira is not present."
    return board


def clone(data: dict[str, Any]) -> dict[str, Any]:
    return deepcopy(data)
