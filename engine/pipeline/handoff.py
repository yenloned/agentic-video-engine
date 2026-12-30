"""Manual Claude handoff, draft resume, and review readiness."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from engine.errors import ApprovalError, ValidationError
from engine.io_utils import read_json, read_text, read_yaml, write_json, write_text
from engine.pipeline.authoring import assert_cursor_may_write, is_external_authoring
from engine.pipeline.character_sheets import inspect_character_sheets
from engine.pipeline.draft_import import parse_draft_document
from engine.pipeline.model_gate import evaluate_model_gate
from engine.pipeline.story_pov import handoff_pov_brief, load_story_pov
from engine.schemas.review import review_blocks_advancement, validate_review_record
from engine.schemas.storyboard import validate_storyboard
from engine.state.machine import transition
from engine.state.manifest_store import load_manifest, save_manifest

HANDOFF_FOOTER = (
    "Paste this prompt into Claude, then paste Claude's complete response "
    "back here. I'll validate it and continue from this step."
)
CORE_PROJECT_FILES = (
    "art-style.md",
    "storytelling.md",
)
OPTIONAL_PRIVATE_FILES = (
    "creative-direction.md",
    "references.md",
    "format-reference.md",
    "references/reel-style.md",
    "character-bible.md",
    "narrator-bible.md",
    "scriptwriting-rules.md",
    "production-guidelines.md",
    "quality-checklist.md",
    "branding.md",
)
WRITER_EPISODE_FILES = (
    "brief.md",
    "payoff-comparison.md",
)


def current_revision(manifest: dict[str, Any]) -> str:
    return f"v{int(manifest.get('script_version') or 1):03d}"


def record_usage_check(manifest: dict[str, Any], gate: dict[str, Any]) -> None:
    manifest["cursor_usage_check"] = {
        "usage": gate["usage"],
        "projection": gate["projection"],
        "model": gate["model"],
        "task": gate["task"],
        "revision": gate["revision"],
        "checked_at": gate["usage"].get("checked_at"),
        "source": gate["usage"].get("source"),
    }


def start_manual_handoff(
    project_path: Path,
    episode_path: Path,
    *,
    task: str,
    model: str,
    usage: dict[str, Any] | None = None,
    estimate_percent: float | None = None,
    findings: str = "",
) -> dict[str, Any]:
    if is_external_authoring(project_path) and task in {"write", "revise"}:
        assert_cursor_may_write(project_path)
    manifest = load_manifest(episode_path)
    revision = current_revision(manifest)
    gate = evaluate_model_gate(
        model=model,
        task=task,
        revision=revision,
        episode_id=manifest["episode_id"],
        usage=usage,
        estimate_percent=estimate_percent,
        decision="B",
    )
    if gate["route"] != "manual":
        raise ValidationError("Manual handoff requires decision B.")
    gate["model_calls"] = 0

    prompt = build_handoff_prompt(
        project_path,
        episode_path,
        task=task,
        revision=revision,
        findings=findings,
    )
    prompt_path = episode_path / "handoff" / f"{task}-{revision}-prompt.md"
    write_text(prompt_path, prompt)
    record_usage_check(manifest, gate)
    manifest["manual_handoff"] = {
        "status": "AWAITING_MANUAL_INPUT",
        "task": task,
        "revision": revision,
        "model": model,
        "prompt_path": str(prompt_path),
        "model_calls": 0,
        "review_complete": False,
        "tests_complete": False,
    }
    manifest["ready_for_human_review"] = False
    if manifest["state"] == "DRAFT":
        transition(manifest, "AWAITING_MANUAL_INPUT")
    save_manifest(episode_path, manifest)
    return {
        "status": "AWAITING_MANUAL_INPUT",
        "prompt_path": str(prompt_path),
        "prompt": prompt,
        "model_calls": 0,
        "footer": HANDOFF_FOOTER,
    }


def resume_pasted_draft(
    project_path: Path,
    episode_path: Path,
    pasted: str,
) -> dict[str, Any]:
    if is_external_authoring(project_path):
        raise ValidationError(
            "This project uses external authoring. Import the Claude JSON response "
            "instead of a Cursor-written draft."
        )
    manifest = load_manifest(episode_path)
    handoff = manifest.get("manual_handoff") or {}
    if handoff.get("status") != "AWAITING_MANUAL_INPUT":
        raise ValidationError("No manual handoff is awaiting input for this episode.")
    parsed = parse_draft_document(pasted)
    header = parsed["header"]
    if header.get("episode_id") != manifest["episode_id"]:
        raise ValidationError(
            f"Pasted draft episode_id {header.get('episode_id')} does not match {manifest['episode_id']}."
        )
    pending_task = str(handoff.get("task") or "")
    if pending_task == "review":
        raise ValidationError("A review handoff must resume with a review record, not a rewritten draft.")

    previous = current_revision(manifest)
    _preserve_revision(episode_path, previous)
    next_number = int(manifest.get("script_version") or 1) + 1
    revision = f"v{next_number:03d}"
    parsed["storyboard"]["script_version"] = revision
    parsed["storyboard"]["episode_id"] = manifest["episode_id"]
    validate_storyboard(parsed["storyboard"])

    write_text(episode_path / "script.md", parsed["script"])
    write_json(episode_path / "storyboard.json", parsed["storyboard"])
    write_text(episode_path / f"script.{revision}.md", parsed["script"])
    write_json(episode_path / f"storyboard.{revision}.json", parsed["storyboard"])
    write_text(episode_path / "handoff" / f"{pending_task}-{revision}-response.md", pasted)

    for stale_name in ("review.json", "story-qa.json", "story-review.json"):
        stale = episode_path / stale_name
        if stale.is_file():
            stale.unlink()

    manifest["script_version"] = next_number
    manifest["storyboard_version"] = int(manifest.get("storyboard_version") or 1) + 1
    manifest["ready_for_human_review"] = False
    manifest["manual_handoff"] = {
        **handoff,
        "status": "DRAFT_RECEIVED",
        "received_revision": revision,
        "review_complete": False,
        "tests_complete": False,
        "model_calls": 0,
    }
    if manifest["state"] == "AWAITING_MANUAL_INPUT":
        transition(manifest, "DRAFT")
    save_manifest(episode_path, manifest)
    return {
        "episode_id": manifest["episode_id"],
        "previous_revision": previous,
        "revision": revision,
        "state": manifest["state"],
        "ready_for_human_review": False,
        "needs_review": True,
        "needs_tests": True,
    }


def resume_pasted_review(episode_path: Path, pasted: str) -> dict[str, Any]:
    manifest = load_manifest(episode_path)
    handoff = manifest.get("manual_handoff") or {}
    if handoff.get("status") != "AWAITING_MANUAL_INPUT" or handoff.get("task") != "review":
        raise ValidationError("No review handoff is awaiting input for this episode.")
    review = parse_review_document(pasted, episode_id=manifest["episode_id"])
    write_text(episode_path / "handoff" / f"review-{current_revision(manifest)}-response.md", pasted)
    result = mark_review_and_tests(episode_path, review=review, tests_passed=False)
    manifest = load_manifest(episode_path)
    if manifest["state"] == "AWAITING_MANUAL_INPUT":
        transition(manifest, "DRAFT")
    manifest["manual_handoff"]["status"] = "REVIEW_RECEIVED"
    manifest["ready_for_human_review"] = False
    save_manifest(episode_path, manifest)
    result["ready_for_human_review"] = False
    result["needs_tests"] = True
    return result


def parse_review_document(text: str, *, episode_id: str) -> dict[str, Any]:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    first_content = next((line.strip() for line in lines if line.strip()), "")
    if first_content != "REVIEW":
        raise ValidationError("Review must start with a REVIEW header and no extra prose.")
    checks: dict[str, dict[str, str]] = {}
    current: str | None = None
    review_fixes = ""
    for raw in lines:
        line = raw.strip()
        if not line or line == "REVIEW":
            continue
        if ":" not in line:
            raise ValidationError(f"Invalid review line: {line}")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if key in {"escalation", "causality", "payoff", "performance", "delivery"}:
            current = key
            checks[key] = {"verdict": value, "evidence": ""}
            continue
        if key == "evidence" and current:
            checks[current]["evidence"] = value
            continue
        if key == "fixes":
            review_fixes = value
            continue
        raise ValidationError(f"Unexpected review field: {key}")
    if not review_fixes.strip():
        raise ValidationError("Review record needs actionable fixes, or 'none'.")
    review = {
        "episode_id": episode_id,
        "timing_status": "estimated",
        "human_approved": False,
        "checks": checks,
        "fixes": review_fixes.strip(),
    }
    return validate_review_record(review)


def mark_review_and_tests(
    episode_path: Path,
    *,
    review: dict[str, Any] | None = None,
    tests_passed: bool = False,
) -> dict[str, Any]:
    manifest = load_manifest(episode_path)
    if review is not None:
        validate_review_record(review)
        write_json(episode_path / "review.json", review)
    review_path = episode_path / "review.json"
    review_complete = False
    blocked = None
    if review_path.is_file():
        stored = validate_review_record(read_json(review_path))
        blocked = review_blocks_advancement(stored)
        review_complete = blocked is None
    tests_complete = bool(tests_passed)
    ready = bool(review_complete and tests_complete and blocked is None)
    manifest["ready_for_human_review"] = ready
    handoff = dict(manifest.get("manual_handoff") or {})
    handoff["review_complete"] = review_complete
    handoff["tests_complete"] = tests_complete
    manifest["manual_handoff"] = handoff
    save_manifest(episode_path, manifest)
    if blocked:
        raise ApprovalError(f"Review check '{blocked}' is REVISE. Return the draft for revision.")
    return {
        "ready_for_human_review": ready,
        "review_complete": review_complete,
        "tests_complete": tests_complete,
        "approved": False,
    }


def build_handoff_prompt(
    project_path: Path,
    episode_path: Path,
    *,
    task: str,
    revision: str,
    findings: str = "",
) -> str:
    project = read_yaml(project_path / "project.yaml")
    characters = read_text(project_path / "characters.yaml")
    narrator = read_text(project_path / "narrator.yaml")
    script = read_text(episode_path / "script.md") if (episode_path / "script.md").is_file() else ""
    storyboard = read_text(episode_path / "storyboard.json") if (episode_path / "storyboard.json").is_file() else ""
    extras = []
    seen = set(CORE_PROJECT_FILES)
    for name in OPTIONAL_PRIVATE_FILES:
        if name in seen:
            continue
        path = project_path / name
        if path.is_file():
            text = read_text(path)
            if name == "references/reel-style.md":
                from engine.pipeline.reel_reference import usable_reel_style_text

                usable = usable_reel_style_text(project_path)
                if not usable:
                    continue
                text = usable
            if name == "format-reference.md" and "imported-from: muse-reel-reference" in text:
                continue
            extras.append(f"## {name}\n\n{text.strip()}")
            seen.add(name)

    task_line = {
        "write": "Write one new DRAFT.",
        "revise": "Revise the current DRAFT.",
        "review": "Independently review the current DRAFT. Do not rewrite or approve it.",
    }.get(task)
    if not task_line:
        raise ValidationError("Task must be write, revise, or review.")

    episode_cfg = project.get("episode") or {}
    sheet_report = inspect_character_sheets(project_path)
    sections = [
        "You are helping write or review a private short-form episode draft.",
        "You cannot read local files or earlier chats. Use only this prompt.",
        "",
        f"TASK: {task_line}",
        f"Episode ID: {episode_path.name}",
        f"Revision: {revision}",
        f"Project language: {project.get('language')}",
        (
            "Target duration seconds: "
            f"{episode_cfg.get('target_seconds_min')} to {episode_cfg.get('target_seconds_max')}"
        ),
        (
            "Preferred duration seconds: "
            f"{episode_cfg.get('preferred_seconds_min')} to {episode_cfg.get('preferred_seconds_max')}"
        ),
        "",
        "Keep the episode unapproved. Do not generate media, publish,",
        "invent a verified runtime, or claim human approval.",
        "Treat pending approval_status as unapproved canon.",
        "If a personality, wardrobe, or other trait is missing, you may propose it",
        "only as PENDING DRAFT. Do not present a proposal as approved canon.",
        "Do not invent a locked visual trait that contradicts the files.",
        "",
        "## Write brief",
        _write_brief(project_path, episode_path, task),
        "",
        "## Character sheet status",
        json_dumps(sheet_report),
        "",
        "## project.yaml",
        read_text(project_path / "project.yaml").strip(),
        "",
        "## characters.yaml",
        "Treat approval_status pending, if present, as unapproved.",
        "Missing traits may be proposed only as PENDING DRAFT.",
        characters.strip(),
        "",
        "## narrator.yaml",
        narrator.strip(),
        "",
        "## art-style.md",
        read_text(project_path / "art-style.md").strip(),
        "",
        "## storytelling.md",
        read_text(project_path / "storytelling.md").strip(),
    ]
    sections.extend(["", *extras] if extras else [])
    if task != "write":
        sections.extend(
            [
                "",
                "## Current script",
                script.strip(),
                "",
                "## Current storyboard",
                storyboard.strip(),
            ]
        )
    if task != "review":
        for name in WRITER_EPISODE_FILES:
            path = episode_path / name
            if path.is_file():
                sections.extend(["", f"## {name}", read_text(path).strip()])
        if findings.strip():
            sections.extend(["", "## Findings to address", findings.strip()])
        sections.extend(["", _draft_output_format(episode_path.name, revision)])
    else:
        sections.extend(
            [
                "",
                "Review the current draft as a skeptical first-time viewer.",
                "Do not use any writer rationale. Do not invent missing story information.",
                "Do not rewrite or approve the draft.",
                "Return PASS, REVISE, or BLOCK with evidence.",
                "BLOCK is for contradictions, broken causality, or a material POV violation.",
                "REVISE is for weak comedy, missing information, or unresolved plausibility.",
                "Check whether the story stays inside the configured story POV.",
                "Keep logic, POV, and comedy findings distinct.",
                "PASS is not human approval.",
            ]
        )
        sections.extend(["", _review_output_format()])
    sections.extend(
        [
            "",
            "This prompt contains private creative material. Share it only if the user chooses to.",
            "",
            HANDOFF_FOOTER,
        ]
    )
    return "\n".join(sections).strip() + "\n"


def json_dumps(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False)


def _write_brief(project_path: Path, episode_path: Path, task: str) -> str:
    lines = [
        f"Project: {project_path.name}",
        f"Episode: {episode_path.name}",
        f"Task: {task}",
        "Use the customized project language for spoken text and captions.",
        "One narrator reads every spoken line.",
        handoff_pov_brief(load_story_pov(project_path)),
        "Write a story-logic.json packet with object identity, locations, transitions,",
        "character knowledge, causal claims, payoff facts, and pov.owner when the project POV is fixed.",
        "Do not invent missing identities.",
        "If this project uses internal authoring and no episode topic is locked,",
        "the writer may choose one familiar everyday conflict that fits the series files.",
        "Keep the episode short, visual, and original.",
        "Do not copy another creator's characters, jokes, branding, or narrator voice.",
    ]
    brief = episode_path / "brief.md"
    if brief.is_file():
        lines.extend(["", "Locked episode brief:", read_text(brief).strip()])
    return "\n".join(lines)


def _preserve_revision(episode_path: Path, revision: str) -> None:
    script = episode_path / "script.md"
    storyboard = episode_path / "storyboard.json"
    script_copy = episode_path / f"script.{revision}.md"
    storyboard_copy = episode_path / f"storyboard.{revision}.json"
    if script.is_file() and not script_copy.is_file():
        shutil.copyfile(script, script_copy)
    if storyboard.is_file() and not storyboard_copy.is_file():
        shutil.copyfile(storyboard, storyboard_copy)


def _draft_output_format(episode_id: str, revision: str) -> str:
    return f"""## Required output format

Return exactly one DRAFT and no extra prose.
Keep episode_id and revision exactly as shown.
Replace the sample story with this episode. Keep the same field names.

DRAFT
episode_id: {episode_id}
revision: {revision}
title: Locked door
target_runtime_seconds: 12

SHOT 1
start_seconds: 0.0
end_seconds: 6.0
beat: The courier finds the door locked.
visible_action: The courier tries the handle.
spoken_text:
The door is locked.
silence: 0.5s after the line
image_prompt: An original night courier beside a locked office door.
video_prompt: The courier checks the handle and waits.

SHOT 2
start_seconds: 6.0
end_seconds: 12.0
beat: The light stays off, so nobody is coming.
visible_action: The courier looks at the dark window and stops knocking.
spoken_text:
The light stays off.
silence: hold the last look
image_prompt: The same courier looking at a dark office window.
video_prompt: The courier looks up, then stops knocking.

Spoken text must not contain speaker labels or stage directions.
Keep intentional silence on its own field.
Mark timings as estimates. Do not claim a verified runtime."""


def _review_output_format() -> str:
    return """## Required review format

Return a review record only. Do not rewrite the draft. Do not approve it.
Use PASS, REVISE, or NEEDS HUMAN REVIEW. Give specific line or shot evidence.

REVIEW
escalation: PASS
evidence: Shot 2 changes the choice after the setup.
causality: PASS
evidence: Removing the locked door would remove the wait.
payoff: NEEDS HUMAN REVIEW
evidence: The dark window is the ending beat. Humour still needs a human.
performance: PASS
evidence: The locked handle is visible. The narrator does not explain the lock.
delivery: NEEDS HUMAN REVIEW
evidence: Timing is estimated until a narration track exists.
fixes: none"""
