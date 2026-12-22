"""Comedy and payoff review. Separate from technical storyboard validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.schemas.story_qa import finding

COMEDY_CHECKS = (
    "premise",
    "setup",
    "escalation",
    "punchline_understandable",
    "payoff",
    "unexplained_information",
    "natural_humour",
    "pacing",
    "visual_joke",
    "runtime",
)


def review_comedy(
    storyboard: dict[str, Any],
    logic_findings: list[dict[str, Any]],
    *,
    project_path: Path | None = None,
    packet: dict[str, Any] | None = None,
) -> dict[str, Any]:
    shots = sorted(storyboard.get("shots") or [], key=lambda item: int(item.get("order") or 0))
    findings: list[dict[str, Any]] = []
    comedy_project = _project_is_comedy(project_path)
    unexplained = [
        item
        for item in logic_findings
        if item.get("check") in {"object_identity", "audience_comprehension", "setup_payoff", "logic_packet"}
    ]
    if unexplained:
        findings.append(
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="unexplained_information",
                evidence=(
                    "The story asks the audience to use information that is not established: "
                    + unexplained[0]["evidence"]
                ),
                shot_ids=list(unexplained[0].get("shot_ids") or []),
            )
        )

    if comedy_project:
        findings.extend(_comedy_structure_findings(shots, packet))

    findings.extend(_silent_ending_findings(shots, packet, findings))
    findings.extend(_timing_label_findings(storyboard))

    blocking = [item for item in findings if item["severity"] in {"REVISE", "BLOCK"}]
    verdict = "REVISE" if blocking else "PASS"
    return {
        "verdict": verdict,
        "comedy_project": comedy_project,
        "checks": {name: _check_summary(name, findings) for name in COMEDY_CHECKS},
        "findings": findings,
        "project_preferences": _project_preferences(project_path),
    }


def _comedy_structure_findings(
    shots: list[dict[str, Any]],
    packet: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    if not shots:
        return [
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="premise",
                evidence="There are no shots to establish a comic premise.",
            )
        ]
    changed = _state_changes(packet)
    stagnant = _audience_facts_stagnant(packet)
    if packet is not None and len(shots) >= 3 and (changed < 2 or stagnant):
        findings.append(
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="escalation",
                evidence="Later events do not change object state, location, knowledge, or risk.",
                shot_ids=[str(shot.get("id") or "") for shot in shots[1:]],
            )
        )
    duration = sum(float(shot.get("duration_seconds") or 0) for shot in shots)
    if packet is not None and duration > 40 and changed < 2:
        findings.append(
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="runtime",
                evidence="The runtime is long for a story whose declared state never develops.",
            )
        )
    return findings


def _silent_ending_findings(
    shots: list[dict[str, Any]],
    packet: dict[str, Any] | None,
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if not shots:
        return []
    last = shots[-1]
    spoken = str(last.get("spoken_text") or last.get("narration") or "").strip()
    if spoken:
        return []
    if any(item.get("check") in {"payoff", "escalation", "unexplained_information"} for item in existing):
        return []
    if packet is None:
        return [
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="visual_joke",
                evidence=(
                    "The last shot is silent, and no continuity packet shows a prior change "
                    "for that reaction to land on."
                ),
                shot_ids=[str(last.get("id") or "")],
            )
        ]
    if (_state_changes(packet) >= 2 and not _audience_facts_stagnant(packet)) or _payoff_adds_fact(packet):
        return []
    return [
        finding(
            category="COMEDY WEAKNESS",
            severity="REVISE",
            check="visual_joke",
            evidence=(
                "The last shot is silent, but the declared story state does not change enough "
                "for that reaction to finish a payoff."
            ),
            shot_ids=[str(last.get("id") or "")],
        )
    ]


def _timing_label_findings(storyboard: dict[str, Any]) -> list[dict[str, Any]]:
    status = str(storyboard.get("timing_status") or "estimated")
    if status == "verified_narration":
        return []
    return [
        finding(
            category="SUBJECTIVE CREATIVE PREFERENCE",
            severity="PASS",
            check="runtime",
            evidence="Timing remains ESTIMATED until actual narration timing is measured.",
        )
    ]


def _project_is_comedy(project_path: Path | None) -> bool:
    if project_path is None:
        return False
    texts = []
    for name in ("storytelling.md", "creative-direction.md", "project.yaml"):
        path = project_path / name
        if path.is_file():
            texts.append(path.read_text(encoding="utf-8").lower())
    blob = "\n".join(texts)
    return any(token in blob for token in ("comedy", "joke", "punchline", "humour", "humor"))


def _project_preferences(project_path: Path | None) -> dict[str, Any]:
    if project_path is None:
        return {}
    prefs: dict[str, Any] = {"comedy_project": _project_is_comedy(project_path)}
    narrator = project_path / "narrator.yaml"
    if narrator.is_file():
        prefs["narrator_file"] = "narrator.yaml"
    return prefs


def _state_changes(packet: dict[str, Any] | None) -> int:
    if not packet:
        return 0
    changes = 0
    last: dict[str, str] = {}
    for event in packet.get("events") or []:
        for object_id, state in (event.get("object_states") or {}).items():
            marker = str((state or {}).get("location") or "") + "|" + str((state or {}).get("state") or "")
            if object_id in last and last[object_id] != marker:
                changes += 1
            last[object_id] = marker
        changes += len(event.get("transitions") or [])
        changes += len(event.get("character_moves") or [])
        changes += len(event.get("knowledge_gained") or [])
    return changes


def _audience_facts_stagnant(packet: dict[str, Any] | None) -> bool:
    if not packet:
        return False
    facts = [
        tuple(str(item) for item in (event.get("audience_sees") or []))
        for event in packet.get("events") or []
    ]
    return len(facts) >= 2 and len(set(facts)) == 1


def _payoff_adds_fact(packet: dict[str, Any]) -> bool:
    payoff_shot = str((packet.get("payoff") or {}).get("shot_id") or "")
    events = sorted(packet.get("events") or [], key=lambda item: int(item.get("order") or 0))
    if len(events) < 2:
        return False
    earlier: set[str] = set()
    for event in events:
        sees = {str(item) for item in (event.get("audience_sees") or [])}
        if str(event.get("shot_id")) == payoff_shot:
            return bool(sees - earlier)
        earlier.update(sees)
    return False


def _check_summary(name: str, findings: list[dict[str, Any]]) -> dict[str, str]:
    related = [item for item in findings if item.get("check") == name and item.get("severity") != "PASS"]
    if related:
        return {"verdict": related[0]["severity"], "evidence": related[0]["evidence"]}
    return {"verdict": "PASS", "evidence": f"No blocking issue recorded for {name}."}
