"""Story quality gates. Automated PASS is not human approval."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from engine.errors import ApprovalError, ValidationError
from engine.io_utils import read_json, read_text, read_yaml, write_json
from engine.pipeline.authoring import NEW_STORY_REQUIRED, external_needs_new_story
from engine.pipeline.independent_review import independent_story_review
from engine.pipeline.story_pov import load_story_pov
from engine.schemas.project import load_project_config

QA_FILE = "story-qa.json"
PACKET_FILE = "story-logic.json"
REVIEW_FILE = "story-review.json"
MAX_DEFAULT_REVISIONS = 2
QA_VERSION = "4"


def run_story_qa(project_path: Path, episode_path: Path) -> dict[str, Any]:
    if external_needs_new_story(project_path, episode_path):
        raise ValidationError(NEW_STORY_REQUIRED)
    script = read_text(episode_path / "script.md") if (episode_path / "script.md").is_file() else ""
    storyboard = read_json(episode_path / "storyboard.json") if (episode_path / "storyboard.json").is_file() else {}
    packet = _load_packet(episode_path)
    fingerprint = _fingerprint(script, storyboard, packet, load_story_pov(project_path))
    previous = _load_qa(episode_path)
    reusable = previous and previous.get("fingerprint") == fingerprint
    if reusable and previous.get("verdict") in {"PASS", "REVISE", "BLOCK"}:
        previous["reused"] = True
        return previous

    attempts = int((previous or {}).get("attempts") or 0) + 1
    max_attempts = _max_attempts(project_path)
    review = independent_story_review(
        script=script,
        storyboard=storyboard if isinstance(storyboard, dict) else {},
        packet=packet,
        project_path=project_path,
        episode_path=episode_path,
    )
    logic_status = _stage_status(
        review["findings"],
        {
            "object_identity",
            "object_continuity",
            "spatial_continuity",
            "character_knowledge",
            "timeline",
            "causality",
            "setup_payoff",
            "audience_comprehension",
            "logic_packet",
            "intentional_absurdity",
            "pov",
        },
    )
    pov_status = _stage_status(review["findings"], {"pov"})
    comedy_status = "PASS" if review["comedy"]["verdict"] == "PASS" else "REVISE"
    if review["verdict"] == "BLOCK":
        if any(item.get("severity") == "BLOCK" for item in review["findings"] if item.get("check") != "runtime"):
            logic_status = "BLOCK"
    continuity_status = _stage_status(
        review["findings"],
        {"object_continuity", "spatial_continuity", "continuity", "object_identity"},
    )
    timing_status = str((storyboard or {}).get("timing_status") or "estimated")
    report = {
        "episode_id": episode_path.name,
        "fingerprint": fingerprint,
        "attempts": attempts,
        "max_attempts": max_attempts,
        "revision_budget_exhausted": attempts > max_attempts and review["verdict"] != "PASS",
        "verdict": review["verdict"],
        "human_approved": False,
        "timing_status": "ESTIMATED" if timing_status != "verified_narration" else "verified_narration",
        "reused": False,
        "stages": {
            "concept": {"status": "PASS" if script.strip() else "REVISE"},
            "logic": {"status": logic_status},
            "pov": {"status": pov_status},
            "comedy": {"status": comedy_status},
            "continuity": {"status": continuity_status},
            "narration_timing": {
                "status": "PASS",
                "timing_status": "ESTIMATED" if timing_status != "verified_narration" else "verified_narration",
            },
            "human_approval": {"status": "PENDING", "approved": False},
        },
        "review": review,
        "history": list((previous or {}).get("history") or []),
    }
    if report["stages"]["comedy"]["status"] == "PASS" and review["verdict"] == "REVISE":
        report["stages"]["comedy"]["status"] = "REVISE"
    if review["verdict"] == "BLOCK":
        if report["stages"]["logic"]["status"] == "PASS":
            report["stages"]["logic"]["status"] = "BLOCK"
    report["history"].append(
        {
            "attempt": attempts,
            "verdict": review["verdict"],
            "fingerprint": fingerprint,
            "finding_count": len(review["findings"]),
        }
    )
    write_json(episode_path / REVIEW_FILE, review)
    write_json(episode_path / QA_FILE, report)
    return report


def require_story_qa(project_path: Path, episode_path: Path) -> dict[str, Any]:
    report = run_story_qa(project_path, episode_path)
    if report.get("verdict") != "PASS":
        raise ApprovalError(
            "Story QA verdict is "
            f"{report.get('verdict')}. Revise the draft and run `agentic-video episode qa` again. "
            "Automated review is not human approval."
        )
    return report


def story_qa_blocks_production(episode_path: Path) -> str | None:
    path = episode_path / QA_FILE
    if not path.is_file():
        return "missing"
    report = read_json(path)
    verdict = str(report.get("verdict") or "")
    if verdict != "PASS":
        return verdict or "missing"
    return None


def _load_packet(episode_path: Path) -> dict[str, Any] | None:
    path = episode_path / PACKET_FILE
    if not path.is_file():
        return None
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValidationError("story-logic.json must be an object.")
    return data


def _load_qa(episode_path: Path) -> dict[str, Any] | None:
    path = episode_path / QA_FILE
    if not path.is_file():
        return None
    data = read_json(path)
    return data if isinstance(data, dict) else None


def _fingerprint(
    script: str,
    storyboard: Any,
    packet: dict[str, Any] | None,
    story_pov: dict[str, str] | None = None,
) -> str:
    payload = (
        QA_VERSION
        + "\n"
        + script
        + "\n"
        + str(storyboard)
        + "\n"
        + str(packet)
        + "\n"
        + str(story_pov or {})
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _max_attempts(project_path: Path) -> int:
    try:
        config = load_project_config(project_path)
        return int((config.get("credits") or {}).get("max_retries") or MAX_DEFAULT_REVISIONS)
    except Exception:
        yaml_path = project_path / "project.yaml"
        if yaml_path.is_file():
            config = read_yaml(yaml_path)
            return int((config.get("credits") or {}).get("max_retries") or MAX_DEFAULT_REVISIONS)
        return MAX_DEFAULT_REVISIONS


def _stage_status(findings: list[dict[str, Any]], checks: set[str]) -> str:
    related = [item for item in findings if item.get("check") in checks]
    if any(item.get("severity") == "BLOCK" for item in related):
        return "BLOCK"
    if any(item.get("severity") == "REVISE" for item in related):
        return "REVISE"
    return "PASS"
