"""Deterministic story-logic checks against a structured continuity packet."""

from __future__ import annotations

from typing import Any

from engine.schemas.story_qa import finding, validate_logic_packet


def validate_story_logic(packet: dict[str, Any]) -> list[dict[str, Any]]:
    data = validate_logic_packet(packet)
    findings: list[dict[str, Any]] = []
    findings.extend(_check_object_identity(data))
    findings.extend(_check_declared_objects_used(data))
    findings.extend(_check_object_transitions(data))
    findings.extend(_check_spatial_continuity(data))
    findings.extend(_check_character_knowledge(data))
    findings.extend(_check_timeline(data))
    findings.extend(_check_causality(data))
    findings.extend(_check_setup_and_payoff(data))
    findings.extend(_check_absurdity_rules(data))
    return findings


def check_packet_coverage(packet: dict[str, Any], storyboard: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare declared continuity with the storyboard shot list. Do not infer a plot from keywords."""
    findings: list[dict[str, Any]] = []
    shot_ids = [str(shot.get("id") or "") for shot in storyboard.get("shots") or [] if shot.get("id")]
    event_ids = [str(event.get("shot_id") or "") for event in packet.get("events") or []]
    missing_events = [shot_id for shot_id in shot_ids if shot_id not in event_ids]
    extra_events = [shot_id for shot_id in event_ids if shot_id not in shot_ids]
    if missing_events:
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="REVISE",
                check="continuity",
                evidence="The logic packet has no event for shots: " + ", ".join(missing_events) + ".",
                shot_ids=missing_events,
            )
        )
    if extra_events:
        findings.append(
            finding(
                category="CONFIRMED CONTRADICTION",
                severity="BLOCK",
                check="continuity",
                evidence=(
                    "The logic packet cites shots that are not in the storyboard: "
                    + ", ".join(extra_events)
                    + "."
                ),
                shot_ids=extra_events,
            )
        )
    payoff_shot = str((packet.get("payoff") or {}).get("shot_id") or "")
    if payoff_shot and shot_ids and payoff_shot not in shot_ids:
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="setup_payoff",
                evidence=f"Payoff shot '{payoff_shot}' is not in the storyboard.",
            )
        )
    return findings


def _check_object_identity(packet: dict[str, Any]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in packet["objects"]:
        grouped.setdefault(str(item.get("kind")), []).append(item)
    findings: list[dict[str, Any]] = []
    for kind, items in grouped.items():
        if len(items) < 2:
            continue
        missing = [
            item["id"]
            for item in items
            if not item.get("audience_identity_established") or not _distinguishing_properties(item)
        ]
        if missing:
            findings.append(
                finding(
                    category="MISSING INFORMATION",
                    severity="BLOCK",
                    check="object_identity",
                    evidence=(
                        f"Multiple '{kind}' objects appear without audience-established identities "
                        f"or distinguishing properties: {', '.join(missing)}."
                    ),
                )
            )
    return findings


def _check_declared_objects_used(packet: dict[str, Any]) -> list[dict[str, Any]]:
    used = {
        str(object_id)
        for event in packet["events"]
        for object_id in (event.get("object_states") or {})
    }
    missing = [str(item["id"]) for item in packet["objects"] if str(item["id"]) not in used]
    if not missing:
        return []
    return [
        finding(
            category="MISSING INFORMATION",
            severity="REVISE",
            check="object_continuity",
            evidence="Declared objects never appear in any event: " + ", ".join(missing) + ".",
        )
    ]


def _check_object_transitions(packet: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    last_location: dict[str, str] = {}
    for item in packet["objects"]:
        if item.get("id") and item.get("location"):
            last_location[str(item["id"])] = str(item["location"])
    for event in sorted(packet["events"], key=lambda item: int(item["order"])):
        states = event.get("object_states") or {}
        transitions = {
            str(item.get("object_id")): item for item in (event.get("transitions") or []) if isinstance(item, dict)
        }
        for object_id, state in states.items():
            location = str((state or {}).get("location") or "")
            previous = last_location.get(object_id)
            if previous and location and previous != location:
                transition = transitions.get(object_id)
                cause = str((transition or {}).get("cause") or "").strip()
                if not transition or not cause:
                    findings.append(
                        finding(
                            category="CONFIRMED CONTRADICTION",
                            severity="BLOCK",
                            check="object_continuity",
                            evidence=(
                                f"Object '{object_id}' moves from '{previous}' to '{location}' "
                                f"in {event['shot_id']} without a plausible transition."
                            ),
                            shot_ids=[str(event["shot_id"])],
                        )
                    )
            if location:
                last_location[object_id] = location
    return findings


def _check_spatial_continuity(packet: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    last_locations: dict[str, str] = {}
    for character in packet.get("characters") or []:
        if character.get("id") and character.get("location"):
            last_locations[str(character["id"])] = str(character["location"])
    for event in sorted(packet["events"], key=lambda item: int(item["order"])):
        moves = {
            str(item.get("character_id")): item
            for item in (event.get("character_moves") or [])
            if isinstance(item, dict)
        }
        current = event.get("character_locations") or {}
        for character_id, location in current.items():
            previous = last_locations.get(str(character_id))
            if previous and location and previous != location and str(character_id) not in moves:
                findings.append(
                    finding(
                        category="CONFIRMED CONTRADICTION",
                        severity="BLOCK",
                        check="spatial_continuity",
                        evidence=(
                            f"Character '{character_id}' is in '{previous}' then '{location}' "
                            f"in {event['shot_id']} with no movement shown."
                        ),
                        shot_ids=[str(event["shot_id"])],
                    )
                )
            last_locations[str(character_id)] = str(location)
        for action in event.get("actions") or []:
            needed = str(action.get("requires_object") or "")
            actor = str(action.get("actor") or "")
            if not needed:
                continue
            object_location = str(((event.get("object_states") or {}).get(needed) or {}).get("location") or "")
            actor_location = str((event.get("character_locations") or {}).get(actor) or event.get("location") or "")
            held_by = str(((event.get("object_states") or {}).get(needed) or {}).get("owner") or "")
            if object_location and actor_location and object_location != actor_location and held_by != actor:
                findings.append(
                    finding(
                        category="PLAUSIBILITY CONCERN",
                        severity="REVISE",
                        check="spatial_continuity",
                        evidence=(
                            f"Action '{action.get('id')}' uses '{needed}' in {event['shot_id']}, "
                            "but the object is not shown as accessible to the actor."
                        ),
                        shot_ids=[str(event["shot_id"])],
                    )
                )
    if packet.get("intentional_absurdity"):
        return [item for item in findings if item["category"] != "PLAUSIBILITY CONCERN"]
    return findings


def _check_character_knowledge(packet: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    knows: dict[str, set[str]] = {}
    for character in packet.get("characters") or []:
        knows[str(character.get("id"))] = {str(fact) for fact in (character.get("knows") or [])}
    for event in sorted(packet["events"], key=lambda item: int(item["order"])):
        for gained in event.get("knowledge_gained") or []:
            character_id = str(gained.get("character_id") or "")
            fact = str(gained.get("fact") or "")
            knows.setdefault(character_id, set()).add(fact)
        for action in event.get("actions") or []:
            actor = str(action.get("actor") or "")
            for fact in action.get("uses_knowledge") or []:
                if str(fact) not in knows.get(actor, set()):
                    findings.append(
                        finding(
                            category="CONFIRMED CONTRADICTION",
                            severity="BLOCK",
                            check="character_knowledge",
                            evidence=(
                                f"Character '{actor}' uses '{fact}' in {event['shot_id']} "
                                "without receiving that information."
                            ),
                            shot_ids=[str(event["shot_id"])],
                        )
                    )
    return findings


def _check_timeline(packet: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    previous = 0
    for event in packet["events"]:
        order = int(event["order"])
        if order <= previous:
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="timeline",
                    evidence=f"Event order {order} in {event['shot_id']} does not follow the previous shot.",
                    shot_ids=[str(event["shot_id"])],
                )
            )
        previous = order
    return findings


def _check_causality(packet: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    events = {str(event["shot_id"]): event for event in packet["events"]}
    action_ids = {
        str(action.get("id"))
        for event in packet["events"]
        for action in (event.get("actions") or [])
        if action.get("id")
    }
    for claim in packet.get("causal_claims") or []:
        cause = str(claim.get("cause_action") or "")
        effect = str(claim.get("effect") or "")
        shot_id = str(claim.get("demonstrated_in_shot") or "")
        event = events.get(shot_id)
        visible = set()
        if event:
            visible.update(str(item) for item in (event.get("audience_sees") or []))
            visible.update(str(action.get("id")) for action in (event.get("actions") or []))
            visible.update(str(action.get("effect") or "") for action in (event.get("actions") or []))
        if cause not in action_ids or not event or effect not in visible:
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="causality",
                    evidence=(
                        f"Causal claim '{claim.get('id') or cause}' says '{cause}' produces '{effect}', "
                        "but that effect is not demonstrated in the cited shot."
                    ),
                    shot_ids=[shot_id] if shot_id else [],
                )
            )
    return findings


def _check_setup_and_payoff(packet: dict[str, Any]) -> list[dict[str, Any]]:
    payoff = packet["payoff"]
    payoff_shot = str(payoff["shot_id"])
    established: set[str] = set()
    payoff_order = None
    for event in sorted(packet["events"], key=lambda item: int(item["order"])):
        established.update(str(item) for item in (event.get("audience_sees") or []))
        established.update(str(item) for item in (event.get("audience_hears") or []))
        if str(event["shot_id"]) == payoff_shot:
            payoff_order = int(event["order"])
            break
    if payoff_order is None:
        return [
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="setup_payoff",
                evidence=f"Payoff shot '{payoff_shot}' is not in the event list.",
            )
        ]
    missing = [fact for fact in payoff.get("depends_on") or [] if str(fact) not in established]
    if missing:
        return [
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="setup_payoff",
                evidence=(
                    "The payoff depends on information never established for the audience: "
                    + ", ".join(str(item) for item in missing)
                    + "."
                ),
                shot_ids=[payoff_shot],
            )
        ]
    return []


def _check_absurdity_rules(packet: dict[str, Any]) -> list[dict[str, Any]]:
    if not packet.get("intentional_absurdity"):
        return []
    rules = [str(rule) for rule in (packet.get("absurdity_rules") or []) if str(rule).strip()]
    established: set[str] = set()
    for event in packet["events"]:
        established.update(str(item) for item in (event.get("audience_sees") or []))
        established.update(str(item) for item in (event.get("audience_hears") or []))
    missing = [rule for rule in rules if rule not in established]
    if not rules or missing:
        return [
            finding(
                category="MISSING INFORMATION",
                severity="REVISE",
                check="intentional_absurdity",
                evidence=(
                    "Intentional absurdity is claimed, but the audience is not shown the comic rule first: "
                    + (", ".join(missing) if missing else "no absurdity_rules listed")
                    + "."
                ),
            )
        ]
    return []


def _distinguishing_properties(item: dict[str, Any]) -> bool:
    properties = item.get("properties") or {}
    if not isinstance(properties, dict):
        return False
    return any(str(value).strip() for value in properties.values()) or bool(item.get("identity_facts"))
