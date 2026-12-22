"""Skeptical first-time audience review. Writer notes are not evidence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.io_utils import read_json, read_text
from engine.pipeline.comedy_review import review_comedy
from engine.pipeline.story_logic import check_packet_coverage, validate_story_logic
from engine.pipeline.story_pov import check_story_pov, load_story_pov
from engine.schemas.story_qa import finding, validate_review_report, verdict_from_findings

WRITER_NOTE_MARKERS = (
    "PENDING DRAFT",
    "writer note",
    "Status: DRAFT",
)


def independent_story_review(
    *,
    script: str,
    storyboard: dict[str, Any],
    packet: dict[str, Any] | None = None,
    project_path=None,
    episode_path=None,
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    _audience_script(script)
    brief = ""
    if episode_path is not None:
        brief_path = Path(episode_path) / "brief.md"
        if brief_path.is_file():
            brief = read_text(brief_path)
    findings.extend(
        check_story_pov(
            policy=load_story_pov(project_path),
            packet=packet,
            storyboard=storyboard if isinstance(storyboard, dict) else {},
            episode_brief=brief,
        )
    )
    if packet is None:
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="REVISE",
                check="logic_packet",
                evidence=(
                    "No story-logic.json packet is present. Object identity, knowledge, "
                    "and causal claims cannot be treated as established."
                ),
            )
        )
    else:
        findings.extend(validate_story_logic(packet))
        findings.extend(check_packet_coverage(packet, storyboard))

    comedy = review_comedy(
        storyboard,
        findings,
        project_path=project_path,
        packet=packet,
    )
    findings.extend(comedy["findings"])
    findings.extend(_invented_explanation_guard(findings))
    findings.extend(_review_story_checks(episode_path, packet))

    material = [item for item in findings if item.get("severity") in {"BLOCK", "REVISE"}]
    report = {
        "reviewer_role": "independent",
        "audience_stance": "first-time viewer",
        "used_writer_rationale": False,
        "verdict": verdict_from_findings(material),
        "questions": [
            "What actually happened?",
            "Why did it happen?",
            "How does the audience know?",
            "Does the ending make sense?",
            "Is this actually funny?",
            "Am I inventing missing information to make the story work?",
            "Does the story stay inside the configured POV information boundary?",
            "What does the POV character believe, what can the audience see, and what is objectively established?",
            "What triggers the next action?",
            "How does the POV character learn each key fact?",
            "What new comic beat does the ending deliver?",
        ],
        "findings": findings,
        "comedy": {
            "verdict": comedy["verdict"],
            "checks": comedy["checks"],
        },
        "human_approved": False,
    }
    return validate_review_report(report)


def _audience_script(script: str) -> str:
    lines = []
    for line in script.splitlines():
        if any(marker.lower() in line.lower() for marker in WRITER_NOTE_MARKERS):
            continue
        lines.append(line)
    return "\n".join(lines)


def _review_story_checks(episode_path, packet: dict[str, Any] | None) -> list[dict[str, Any]]:
    if episode_path is None:
        return []
    path = Path(episode_path) / "story-checks.json"
    if not path.is_file():
        return []
    checks = read_json(path)
    if not isinstance(checks, dict):
        return [
            finding(
                category="MISSING INFORMATION",
                severity="REVISE",
                check="story_checks",
                evidence="story-checks.json is not an object.",
            )
        ]
    findings: list[dict[str, Any]] = []
    if not checks.get("action_triggers"):
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="REVISE",
                check="causality",
                evidence="No action trigger is recorded for the next important choice or action.",
            )
        )
    if not checks.get("knowledge_paths"):
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="character_knowledge",
                evidence=(
                    "No observable path shows how the POV character learns the key fact. "
                    "Audience knowledge is not automatically character knowledge."
                ),
            )
        )
    payoff_setup = str(checks.get("payoff_setup") or "").strip()
    if not payoff_setup:
        findings.append(
            finding(
                category="COMEDY WEAKNESS",
                severity="REVISE",
                check="payoff",
                evidence=(
                    "The ending has no recorded setup. "
                    "Repeating a fact and holding a reaction is not automatically a payoff."
                ),
            )
        )
    if packet and isinstance(packet.get("payoff"), dict):
        depends = [str(item) for item in (packet["payoff"].get("depends_on") or [])]
        events = packet.get("events") or []
        if events and depends:
            earlier = set()
            for event in events[:-1]:
                earlier.update(str(item) for item in (event.get("audience_sees") or []))
            last_sees = {str(item) for item in (events[-1].get("audience_sees") or [])}
            if last_sees and last_sees <= earlier and last_sees <= set(depends):
                findings.append(
                    finding(
                        category="COMEDY WEAKNESS",
                        severity="REVISE",
                        check="payoff",
                        evidence=(
                            "The last shot only repeats facts the audience already had. "
                            "A held reaction is not a new comic beat by itself."
                        ),
                        shot_ids=[str(events[-1].get("shot_id") or "")],
                    )
                )
    return findings


def _invented_explanation_guard(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not any(item.get("check") == "object_identity" for item in findings):
        return []
    return [
        finding(
            category="MISSING INFORMATION",
            severity="BLOCK",
            check="audience_comprehension",
            evidence=(
                "A first-time viewer would have to invent what each similar object is for. "
                "The reviewer must not supply that missing explanation."
            ),
        )
    ]
