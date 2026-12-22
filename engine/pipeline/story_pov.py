"""Load and enforce a project's story POV policy from structured fields."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.io_utils import read_yaml
from engine.schemas.story_qa import finding

SELECTABLE_POV = {"mode": "selectable", "owner": ""}
FALLBACK_CHOICE_MARKERS = (
    "choose a pov",
    "choose the pov",
    "rotate pov",
    "pick a pov",
    "select a pov",
)


def load_story_pov(project_path: Path | None) -> dict[str, str]:
    if project_path is None:
        return dict(SELECTABLE_POV)
    path = Path(project_path) / "project.yaml"
    if not path.is_file():
        return dict(SELECTABLE_POV)
    data = read_yaml(path)
    if not isinstance(data, dict):
        return dict(SELECTABLE_POV)
    raw = data.get("story_pov")
    if not isinstance(raw, dict):
        return dict(SELECTABLE_POV)
    mode = str(raw.get("mode") or "selectable").strip() or "selectable"
    owner = str(raw.get("owner") or "").strip()
    return {"mode": mode, "owner": owner}


def pov_is_fixed(policy: dict[str, str]) -> bool:
    return str(policy.get("mode") or "") == "fixed" and bool(str(policy.get("owner") or "").strip())


def handoff_pov_brief(policy: dict[str, str]) -> str:
    if not pov_is_fixed(policy):
        return (
            "Story POV follows this project's storytelling.md. "
            "Do not invent a narrator POV that replaces the configured story perspective."
        )
    owner = policy["owner"]
    return (
        f"Story POV is fixed for this series. Owner character id: {owner}. "
        "Apply that configured POV. Do not choose, rotate, or override story POV for this episode. "
        "The narrator voice is separate from story POV. Keep the project's single narrator. "
        "Distinguish what the POV character believes, what the audience can see or hear, "
        "and what the episode objectively establishes."
    )


def check_story_pov(
    *,
    policy: dict[str, str],
    packet: dict[str, Any] | None,
    storyboard: dict[str, Any],
    episode_brief: str = "",
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    findings.extend(_check_episode_override(policy, storyboard, packet, episode_brief))
    if not pov_is_fixed(policy):
        return findings
    if packet is None:
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="pov",
                evidence=(
                    "This project has a fixed story POV, but no story-logic.json packet "
                    "records whose experience frames the episode."
                ),
            )
        )
        return findings
    findings.extend(_check_packet_owner(policy, packet))
    findings.extend(_check_information_boundary(policy, packet, storyboard))
    findings.extend(_check_belief_vs_fact(packet))
    return findings


def _check_episode_override(
    policy: dict[str, str],
    storyboard: dict[str, Any],
    packet: dict[str, Any] | None,
    episode_brief: str,
) -> list[dict[str, Any]]:
    if not pov_is_fixed(policy):
        return []
    owner = policy["owner"]
    findings: list[dict[str, Any]] = []
    for source, declared in (
        ("storyboard", _declared_storyboard_pov(storyboard)),
        ("packet", _declared_packet_pov(packet)),
    ):
        if declared.get("mode") and declared["mode"] != "fixed":
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=(
                        f"The {source} declares story_pov.mode '{declared['mode']}', "
                        "but the project POV is fixed."
                    ),
                )
            )
        if declared.get("owner") and declared["owner"] != owner:
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=(
                        f"The {source} sets story POV owner '{declared['owner']}', "
                        f"but the project owner is '{owner}'."
                    ),
                )
            )
    brief = episode_brief.lower()
    if any(marker in brief for marker in FALLBACK_CHOICE_MARKERS):
        findings.append(
            finding(
                category="CONFIRMED CONTRADICTION",
                severity="BLOCK",
                check="pov",
                evidence="The episode brief asks the workflow to choose or rotate POV, but the project POV is fixed.",
            )
        )
    return findings


def _declared_storyboard_pov(storyboard: dict[str, Any]) -> dict[str, str]:
    declared = {"mode": "", "owner": ""}
    nested = storyboard.get("story_pov")
    if isinstance(nested, dict):
        declared["mode"] = str(nested.get("mode") or "").strip()
        declared["owner"] = str(nested.get("owner") or "").strip()
    if storyboard.get("pov_mode"):
        declared["mode"] = str(storyboard.get("pov_mode") or "").strip()
    if storyboard.get("pov_owner"):
        declared["owner"] = str(storyboard.get("pov_owner") or "").strip()
    return declared


def _declared_packet_pov(packet: dict[str, Any] | None) -> dict[str, str]:
    declared = {"mode": "", "owner": ""}
    if packet and isinstance(packet.get("pov"), dict):
        packet_pov = packet["pov"]
        declared["mode"] = str(packet_pov.get("mode") or "").strip()
        declared["owner"] = str(packet_pov.get("owner") or "").strip()
    return declared


def _check_packet_owner(policy: dict[str, str], packet: dict[str, Any]) -> list[dict[str, Any]]:
    pov = packet.get("pov")
    if not isinstance(pov, dict) or not str(pov.get("owner") or "").strip():
        return [
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="pov",
                evidence="A fixed-POV project needs story-logic.json pov.owner matching the project owner.",
            )
        ]
    owner = str(pov.get("owner") or "").strip()
    if owner != policy["owner"]:
        return [
            finding(
                category="CONFIRMED CONTRADICTION",
                severity="BLOCK",
                check="pov",
                evidence=f"Packet pov.owner is '{owner}', but the project owner is '{policy['owner']}'.",
            )
        ]
    return []


def _check_information_boundary(
    policy: dict[str, str],
    packet: dict[str, Any],
    storyboard: dict[str, Any],
) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    owner = policy["owner"]
    payoff_facts = {str(item) for item in ((packet.get("payoff") or {}).get("depends_on") or [])}
    accessible: set[str] = set()
    for event in sorted(packet.get("events") or [], key=lambda item: int(item.get("order") or 0)):
        shot_id = str(event.get("shot_id") or "")
        access = str(event.get("scene_access") or "shared").strip() or "shared"
        privileged = bool(event.get("privileged_information"))
        seen = {str(item) for item in (event.get("audience_sees") or [])}
        heard = {str(item) for item in (event.get("audience_hears") or [])}
        facts = seen | heard
        if access == "insert" and privileged:
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=(
                        f"Insert in {shot_id} is marked as privileged information outside the POV boundary."
                    ),
                    shot_ids=[shot_id],
                )
            )
        if access == "other_private":
            leaked = sorted(facts & payoff_facts)
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=(
                        f"{shot_id} is a private scene outside the fixed POV"
                        + (f" and supplies payoff facts: {', '.join(leaked)}." if leaked else ".")
                    ),
                    shot_ids=[shot_id],
                )
            )
        else:
            accessible.update(facts)
        for thought in event.get("narrated_private_thoughts") or []:
            if not isinstance(thought, dict):
                continue
            character_id = str(thought.get("character_id") or "").strip()
            if character_id and character_id != owner and thought.get("presented_as_fact"):
                findings.append(
                    finding(
                        category="CONFIRMED CONTRADICTION",
                        severity="BLOCK",
                        check="pov",
                        evidence=(
                            f"{shot_id} narrates '{character_id}' private thoughts as fact. "
                            "The audience may only get that character's observable words or actions."
                        ),
                        shot_ids=[shot_id],
                    )
                )
    missing = sorted(payoff_facts - accessible)
    if missing and not any(item.get("check") == "pov" and item.get("severity") == "BLOCK" for item in findings):
        findings.append(
            finding(
                category="MISSING INFORMATION",
                severity="BLOCK",
                check="pov",
                evidence=(
                    "The payoff depends on facts the audience never received inside the POV boundary: "
                    + ", ".join(missing)
                    + "."
                ),
            )
        )
    findings.extend(_check_storyboard_access(storyboard))
    return findings


def _check_storyboard_access(storyboard: dict[str, Any]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for shot in storyboard.get("shots") or []:
        shot_id = str(shot.get("id") or "")
        access = str(shot.get("scene_access") or "").strip()
        if access == "other_private":
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=f"Storyboard shot {shot_id} is marked as a private scene outside the fixed POV.",
                    shot_ids=[shot_id],
                )
            )
        if access == "insert" and shot.get("privileged_information"):
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=f"Storyboard insert {shot_id} introduces privileged information.",
                    shot_ids=[shot_id],
                )
            )
    return findings


def _check_belief_vs_fact(packet: dict[str, Any]) -> list[dict[str, Any]]:
    pov = packet.get("pov") if isinstance(packet.get("pov"), dict) else {}
    objective = {str(item) for item in (pov.get("objective_facts") or [])}
    findings: list[dict[str, Any]] = []
    for belief in pov.get("beliefs") or []:
        if not isinstance(belief, dict):
            continue
        claim = str(belief.get("claim") or "").strip()
        if belief.get("wrong") and claim and claim in objective:
            findings.append(
                finding(
                    category="CONFIRMED CONTRADICTION",
                    severity="BLOCK",
                    check="pov",
                    evidence=(
                        f"Belief '{claim}' is marked wrong, but the packet also lists it as an objective fact."
                    ),
                    shot_ids=[str(belief.get("shot_id") or "")] if belief.get("shot_id") else [],
                )
            )
    return findings
