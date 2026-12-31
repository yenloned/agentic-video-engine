"""Determine the next legal production task from persisted episode state."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.pipeline.authoring import claude_new_episode_origin, external_needs_new_story, is_external_authoring
from engine.pipeline.character_sheets import inspect_character_sheets
from engine.pipeline.manual_media import is_manual_generation, missing_manual_assets
from engine.pipeline.readiness import check_episode_readiness, check_project_customization, episode_needs_writing
from engine.pipeline.reel_reference import load_reel_reference_config, reel_reference_needed
from engine.pipeline.story_qa import story_qa_blocks_production
from engine.projects import list_projects
from engine.schemas.project import load_project_config
from engine.state.manifest_store import load_manifest


def inspect_workspace(root: Path | None = None) -> dict[str, Any]:
    projects = []
    for name in list_projects(root):
        projects.append(inspect_project(name, root=root))
    return {"projects": projects, "next": _first_workspace_action(projects)}


def inspect_project(name: str, root: Path | None = None) -> dict[str, Any]:
    from engine.paths import project_dir

    project_path = project_dir(name, root)
    customization = check_project_customization(project_path, root=root)
    episodes_root = project_path / "episodes"
    episodes = []
    if episodes_root.is_dir():
        for path in sorted(item for item in episodes_root.iterdir() if item.is_dir()):
            if (path / "manifest.json").is_file():
                episodes.append(inspect_episode(project_path, path, root=root))
    return {
        "project_id": name,
        "customization": customization,
        "episodes": episodes,
        "next": episodes[0]["next"] if episodes else _project_create_episode(name, customization),
    }


def inspect_episode(
    project_path: Path,
    episode_path: Path,
    *,
    root: Path | None = None,
) -> dict[str, Any]:
    manifest = load_manifest(episode_path)
    action = next_action(project_path, episode_path, root=root)
    return {
        "project_id": manifest["project_id"],
        "episode_id": manifest["episode_id"],
        "state": manifest["state"],
        "stage": manifest.get("stage"),
        "status": manifest.get("status"),
        "next": action,
    }


def next_action(
    project_path: Path,
    episode_path: Path,
    *,
    root: Path | None = None,
) -> dict[str, Any]:
    project_id = project_path.name
    episode_id = episode_path.name
    manifest = load_manifest(episode_path)
    config = load_project_config(project_path)

    if manifest["state"] == "AWAITING_MANUAL_INPUT":
        handoff = manifest.get("manual_handoff") or {}
        prompt_path = handoff.get("prompt_path")
        if is_external_authoring(project_path):
            command = (
                f"agentic-video episode import-response --project {project_id} "
                f"--episode {episode_id} --from-file path/to/claude-paste.json"
            )
        else:
            command = (
                f"agentic-video episode resume --project {project_id} "
                f"--episode {episode_id} --from-file path/to/pasted-draft.txt"
            )
        return _action(
            "import_handoff",
            "WAITING_FOR_HUMAN",
            "A manual handoff is waiting. Import the pasted response. "
            "Do not invent the missing creative content.",
            command,
            prompt_path=prompt_path,
            execute=False,
        )

    project_report = check_project_customization(project_path, root=root)
    reel_config = load_reel_reference_config(project_path)
    if reel_reference_needed(reel_config):
        missing_reel = [
            item
            for item in project_report["missing"]
            if item["factor"] in {"reel_style", "reel_reference_pages"}
        ]
        if missing_reel:
            return _action(
                "muse_reel_handoff",
                "WAITING_FOR_HUMAN",
                "Required reel-style notes are missing. Export the Muse prompt, wait for the paste, then import it.",
                f"agentic-video project reel-reference {project_id} export-prompt",
                execute=True,
            )

    sheets = inspect_character_sheets(project_path)
    writing_needed = episode_needs_writing(episode_path) or external_needs_new_story(project_path, episode_path)

    if writing_needed:
        if is_external_authoring(project_path):
            mode = "NEW_EPISODE"
            decision = (manifest.get("approvals") or {}).get("script", {}).get("decision")
            if claude_new_episode_origin(episode_path) and decision == "REQUEST_REVISION":
                mode = "REVISE_EPISODE"
            return _action(
                "export_story_prompt",
                "WAITING_FOR_HUMAN",
                "Export a standalone Claude prompt. Cursor must not write the story.",
                f"agentic-video episode export-prompt --project {project_id} --episode {episode_id} --mode {mode}",
                execute=True,
            )
        return _action(
            "write_or_handoff_story",
            "WAITING_FOR_HUMAN",
            "The script is still a placeholder. Write it, or export a complete Claude prompt.",
            f"agentic-video episode check --project {project_id} --episode {episode_id}",
            execute=True,
        )

    qa_block = story_qa_blocks_production(episode_path)
    if qa_block:
        return _action(
            "run_story_qa",
            "READY",
            "A real draft exists. Run story QA before human script approval.",
            f"agentic-video episode qa --project {project_id} --episode {episode_id}",
            execute=True,
        )

    if not manifest["approvals"]["script"].get("approved"):
        decision = (manifest.get("approvals") or {}).get("script", {}).get("decision")
        if decision == "REQUEST_REVISION":
            if is_external_authoring(project_path):
                mode = "REVISE_EPISODE" if claude_new_episode_origin(episode_path) else "NEW_EPISODE"
                return _action(
                    "revise_story",
                    "WAITING_FOR_HUMAN",
                    "Human review requested a revision. Export a Claude prompt. Do not rewrite the draft in Cursor.",
                    f"agentic-video episode export-prompt --project {project_id} --episode {episode_id} --mode {mode}",
                    execute=True,
                )
        return _action(
            "approve_script",
            "WAITING_FOR_APPROVAL",
            "Story QA passed. Stop for human script approval. PASS is not approval.",
            f"agentic-video episode approve --project {project_id} --episode {episode_id} --gate script",
            execute=False,
        )

    if sheets.get("required") and not sheets.get("ready"):
        return _action(
            "character_sheets",
            "WAITING_FOR_HUMAN",
            str(sheets.get("next_action") or "Required character sheets are missing."),
            f"agentic-video project sheets {project_id} check",
            execute=False,
        )

    if not manifest["approvals"]["preflight"].get("approved"):
        if is_manual_generation(config):
            manual = manifest.get("manual_production") or {}
            if manual.get("status") != "WAITING_FOR_HUMAN":
                return _action(
                    "plan_manual_production",
                    "READY",
                    "Export Higgsfield website prompts. "
                    "Website cost stays UNKNOWN until a human records spending approval.",
                    f"agentic-video episode plan --project {project_id} --episode {episode_id}",
                    execute=True,
                )
            return _action(
                "approve_manual_spend",
                "WAITING_FOR_APPROVAL",
                "Manual Higgsfield prompts are ready. Approve spending only after you accept the unknown website cost.",
                f"agentic-video episode approve --project {project_id} --episode {episode_id} --gate preflight",
                execute=False,
            )
        credits = manifest.get("credits") or {}
        if not credits.get("estimate_reliable"):
            return _action(
                "plan_paid_generation",
                "READY",
                "Build a generation plan and a reliable credit estimate. If the estimate is missing, stop.",
                f"agentic-video episode plan --project {project_id} --episode {episode_id}",
                execute=True,
            )
        return _action(
            "approve_spend",
            "WAITING_FOR_APPROVAL",
            "A credit estimate is stored. Stop for spending approval. Do not generate yet.",
            f"agentic-video episode approve --project {project_id} --episode {episode_id} --gate preflight",
            execute=False,
        )

    if is_manual_generation(config):
        missing = missing_manual_assets(episode_path, manifest)
        if missing:
            first = missing[0]
            return _action(
                "import_manual_asset",
                "WAITING_FOR_HUMAN",
                f"Import the Higgsfield website output for {first['shot_id']} {first['kind']}.",
                (
                    f"agentic-video episode import-asset --project {project_id} --episode {episode_id} "
                    f"--shot {first['shot_id']} --kind {first['kind']} --from-file path/to/file"
                ),
                missing=missing,
                execute=False,
            )
    elif manifest["state"] in {"PREFLIGHT_APPROVED", "FAILED", "GENERATING"}:
        return _action(
            "generate_cli",
            "READY",
            "Paid CLI generation is a dry run until --execute --confirm-spend.",
            f"agentic-video episode generate --project {project_id} --episode {episode_id}",
            execute=False,
        )

    assembly = manifest.get("assembly") or {}
    if manifest["state"] in {"REVIEW_REQUIRED", "GENERATING", "FINAL_REVIEW"} and not assembly.get("validated"):
        return _action(
            "assemble",
            "READY",
            "Required clips are present. Assemble a preview with FFmpeg.",
            f"agentic-video episode assemble --project {project_id} --episode {episode_id}",
            execute=True,
        )

    if manifest["state"] in {"REVIEW_REQUIRED", "FINAL_REVIEW"} and not manifest["approvals"]["assets"].get("approved"):
        return _action(
            "approve_assets",
            "WAITING_FOR_APPROVAL",
            "Review the generated assets. Do not approve them automatically.",
            f"agentic-video episode approve --project {project_id} --episode {episode_id} --gate assets",
            execute=False,
        )

    if manifest["state"] == "FINAL_REVIEW" and not manifest["approvals"]["final"].get("approved"):
        return _action(
            "approve_final",
            "WAITING_FOR_APPROVAL",
            "Stop for final human review. Do not mark the episode completed before that approval.",
            f"agentic-video episode approve --project {project_id} --episode {episode_id} --gate final",
            execute=False,
        )

    if manifest["state"] == "COMPLETED":
        return _action(
            "export",
            "DONE",
            "Final approval is recorded. Export only after output validation.",
            f"agentic-video episode export --project {project_id} --episode {episode_id}",
            execute=True,
        )

    check = check_episode_readiness(
        project_path,
        episode_path,
        require_models=not is_manual_generation(config),
        root=root,
    )
    if not check["ready"]:
        first = (check.get("missing") or [{}])[0]
        return _action(
            "finish_customization",
            "BLOCKED",
            str(first.get("ask") or "Customization is incomplete."),
            f"agentic-video episode check --project {project_id} --episode {episode_id}",
            execute=False,
        )
    return _action(
        "inspect_status",
        str(manifest.get("status") or "READY"),
        "No automatic step is available. Inspect persisted episode status.",
        f"agentic-video episode status --project {project_id} --episode {episode_id}",
        execute=False,
    )


def execute_next(
    project_path: Path,
    episode_path: Path,
    *,
    root: Path | None = None,
) -> dict[str, Any]:
    action = next_action(project_path, episode_path, root=root)
    if not action.get("execute"):
        action["executed"] = False
        action["paused"] = True
        return action

    name = action["id"]
    if name == "muse_reel_handoff":
        from engine.pipeline.reel_reference import export_muse_prompt

        exported = export_muse_prompt(project_path, root=root)
        action["result"] = {key: exported[key] for key in exported if key != "prompt"}
        action["prompt"] = exported.get("prompt")
    elif name == "export_story_prompt" or name == "revise_story":
        from engine.pipeline.external_handoff import export_claude_prompt

        mode = "REVISE_EPISODE" if "REVISE_EPISODE" in action["command"] else "NEW_EPISODE"
        exported = export_claude_prompt(project_path, episode_path, mode=mode)
        action["result"] = {key: exported[key] for key in exported if key != "prompt"}
        action["prompt"] = exported.get("prompt")
    elif name == "write_or_handoff_story":
        from engine.credits.cursor_usage import read_cursor_usage
        from engine.pipeline.handoff import start_manual_handoff

        handoff = start_manual_handoff(
            project_path,
            episode_path,
            task="write",
            model="claude",
            usage=read_cursor_usage(),
        )
        action["result"] = {key: handoff[key] for key in handoff if key != "prompt"}
        action["prompt"] = handoff.get("prompt")
    elif name == "run_story_qa":
        from engine.pipeline.story_qa import run_story_qa

        action["result"] = run_story_qa(project_path, episode_path)
    elif name == "plan_manual_production":
        from engine.pipeline.manual_media import plan_manual_production

        action["result"] = plan_manual_production(project_path, episode_path)
    elif name == "plan_paid_generation":
        from engine.pipeline.generate import plan_episode

        action["result"] = plan_episode(project_path, episode_path, None)
    elif name == "assemble":
        from engine.pipeline.assemble import assemble_episode

        action["result"] = {"output": str(assemble_episode(project_path, episode_path, root=root))}
    elif name == "export":
        from engine.pipeline.assemble import export_episode

        action["result"] = {"output": str(export_episode(project_path, episode_path))}
    else:
        action["executed"] = False
        action["paused"] = True
        return action
    action["executed"] = True
    action["paused"] = False
    action["follow_up"] = next_action(project_path, episode_path, root=root)
    return action


def _action(
    action_id: str,
    status: str,
    detail: str,
    command: str,
    *,
    execute: bool,
    **extra: Any,
) -> dict[str, Any]:
    payload = {
        "id": action_id,
        "status": status,
        "detail": detail,
        "command": command,
        "execute": execute,
    }
    payload.update(extra)
    return payload


def _project_create_episode(name: str, customization: dict[str, Any]) -> dict[str, Any]:
    if not customization.get("ready"):
        first = (customization.get("missing") or [{}])[0]
        return _action(
            "finish_customization",
            "BLOCKED",
            str(first.get("ask") or "Finish series customization."),
            f"agentic-video project check {name}",
            execute=False,
        )
    return _action(
        "create_episode",
        "READY",
        "Create the first episode workspace.",
        f"agentic-video episode create --project {name} --episode ep01",
        execute=False,
    )


def _first_workspace_action(projects: list[dict[str, Any]]) -> dict[str, Any] | None:
    for project in projects:
        if project.get("next"):
            return {"project_id": project["project_id"], **project["next"]}
    return None
