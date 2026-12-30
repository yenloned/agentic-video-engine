"""Public setup and production guidelines for the local dashboard."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

from engine.errors import PrivacyError
from engine.paths import projects_dir, workspace_dir
from engine.privacy import missing_gitignore_entries

SAMPLE_LAYOUT = "examples/sample-project/"
CLI_FALLBACK = "If `agentic-video` is not on PATH, use `python -m engine` with the same arguments."


def pipeline_guidelines() -> list[dict[str, Any]]:
    return [
        {
            "id": "init",
            "title": "Initialize and check local tools",
            "detail": (
                "Create the private workspace and confirm Python, FFmpeg, and Git ignore rules. "
                "You can do this before connecting Higgsfield."
            ),
            "commands": ["agentic-video init", "agentic-video doctor"],
        },
        {
            "id": "create",
            "title": "Create a private project",
            "detail": (
                "Copy the public templates into `workspace/projects/<name>/`. "
                f"Clone users should inspect `{SAMPLE_LAYOUT}` for the standard layout. "
                "Do not commit that private folder."
            ),
            "commands": ["agentic-video project create my-series"],
        },
        {
            "id": "customize",
            "title": "Customize the copied series files",
            "detail": (
                "Edit only files under `workspace/projects/<name>/`. Set language, characters, "
                "art style, storytelling, narrator, and branding. If story POV is fixed, set "
                "`story_pov` and keep that owner. Load `creative-direction.md` when it is present."
            ),
            "commands": ["agentic-video project check my-series"],
        },
        {
            "id": "references",
            "title": "Add references, sheets, and optional reel notes",
            "detail": (
                "Keep series references in the private project. If character sheets are required, "
                "store them in `references/character-sheets/<character-id>/`. If the series uses "
                "Instagram reel style, export a Muse prompt, import the notes, and never paste "
                "an Instagram or Muse password."
            ),
            "commands": [
                "agentic-video project sheets my-series check",
                "agentic-video project reel-reference my-series check",
            ],
        },
        {
            "id": "episode",
            "title": "Create an episode and follow the authoring mode",
            "detail": (
                "If the script is still a placeholder, follow `authoring.mode`. External authoring "
                "exports a standalone Claude prompt and imports JSON. Cursor must not choose the "
                "topic or write the story in that mode. Internal authoring writes the draft or "
                "gives one complete Claude prompt."
            ),
            "commands": [
                "agentic-video episode create --project my-series --episode ep01",
                "agentic-video episode check --project my-series --episode ep01",
            ],
        },
        {
            "id": "qa",
            "title": "Run story QA, then stop for human approval",
            "detail": (
                "After a real script and storyboard exist, run story QA. `PASS` only allows human "
                "review. It is not approval and does not start paid production. `REVISE` or `BLOCK` "
                "stays at the script gate."
            ),
            "commands": [
                "agentic-video episode qa --project my-series --episode ep01",
                "agentic-video episode approve --project my-series --episode ep01 --gate script",
            ],
        },
        {
            "id": "produce",
            "title": "Discover models, plan cost, then generate only after approval",
            "detail": (
                "Use the live Higgsfield catalog. Do not invent model IDs or prices. If the "
                "estimate is unreliable, stop. Paid generation needs recorded spending approval "
                "and `--execute --confirm-spend`."
            ),
            "commands": ["agentic-video episode plan --project my-series --episode ep01"],
        },
        {
            "id": "finish",
            "title": "Assemble, review, and export only after final approval",
            "detail": (
                "Assemble with FFmpeg. Captions must already have timestamps. Stop for asset "
                "review and final review. Regeneration writes a new version and leaves approved "
                "files in place. Do not publish unless asked in a later step."
            ),
            "commands": [],
        },
    ]


def inspect_setup(root: Path) -> dict[str, Any]:
    workspace = workspace_dir(root)
    projects = projects_dir(root)
    names = list_private_projects(root)
    sample = root / "examples" / "sample-project"
    gitignore_ok, gitignore_detail = _gitignore_status(root)
    tools = {
        "python": {
            "ok": sys.version_info >= (3, 11),
            "detail": sys.version.split()[0],
        },
        "ffmpeg": _binary_status("ffmpeg"),
        "ffprobe": _binary_status("ffprobe"),
        "gitignore": {"ok": gitignore_ok, "detail": gitignore_detail},
        "workspace": {
            "ok": workspace.is_dir(),
            "detail": str(workspace) if workspace.is_dir() else "workspace/ is missing. Run agentic-video init.",
        },
    }
    return {
        "workspace_exists": workspace.is_dir(),
        "projects_dir_exists": projects.is_dir(),
        "initialized": workspace.is_dir() and projects.is_dir(),
        "has_projects": bool(names),
        "project_names": names,
        "sample_layout": SAMPLE_LAYOUT,
        "sample_layout_exists": sample.is_dir(),
        "sample_files": _sample_files(sample) if sample.is_dir() else [],
        "tools": tools,
        "offline_ready": all(item["ok"] for item in tools.values()),
        "read_only": True,
        "cli_fallback": CLI_FALLBACK,
    }


def list_private_projects(root: Path) -> list[str]:
    base = projects_dir(root)
    if not base.is_dir():
        return []
    names = []
    for path in sorted(base.iterdir()):
        if path.is_dir() and (path / "project.yaml").is_file():
            names.append(path.name)
    return names


def workspace_next_steps(setup: dict[str, Any]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    tools = setup.get("tools") or {}
    if not (tools.get("python") or {}).get("ok", True):
        steps.append(
            _step(
                "install_python",
                "Install Python 3.11 or newer",
                "The engine needs Python 3.11+ before init or project create.",
                "python --version",
            )
        )
    if not setup.get("workspace_exists"):
        steps.append(
            _step(
                "create_workspace",
                "Create the private workspace",
                "No `workspace/` folder exists yet. Initialize it, then run doctor. "
                "This dashboard does not create the folder.",
                "agentic-video init",
            )
        )
        steps.append(
            _step(
                "check_local_tools",
                "Check local tools",
                "Confirm FFmpeg, ffprobe, and that Git ignores `workspace/`.",
                "agentic-video doctor",
            )
        )
    elif not setup.get("initialized"):
        steps.append(
            _step(
                "finish_workspace_setup",
                "Finish workspace setup",
                "`workspace/` exists but `workspace/projects/` is missing. Run init again.",
                "agentic-video init",
            )
        )
    if not setup.get("has_projects"):
        steps.append(
            _step(
                "inspect_public_layout",
                "Inspect the public layout",
                f"Open `{SAMPLE_LAYOUT}` to see the standard private project shape. "
                "That folder uses placeholder characters only.",
                "",
            )
        )
        steps.append(
            _step(
                "create_private_series",
                "Create a private series",
                "Create a project from the public templates, then edit only the copied files "
                "under `workspace/projects/<name>/`.",
                "agentic-video project create my-series",
            )
        )
        steps.append(
            _step(
                "refresh_dashboard",
                "Refresh this dashboard",
                "After the project exists, refresh to see customization, references, and episodes.",
                "",
            )
        )
    else:
        steps.append(
            _step(
                "open_series_customize",
                "Open a series and finish customization",
                "Select a project, complete missing factors, then run the project check. "
                "Do not plan or generate while customization is blocked.",
                "agentic-video project check <name>",
            )
        )
    if not (tools.get("ffmpeg") or {}).get("ok", True) or not (tools.get("ffprobe") or {}).get("ok", True):
        steps.append(
            _step(
                "install_ffmpeg",
                "Install FFmpeg",
                "FFmpeg and ffprobe are required later for assembly and validation.",
                "ffmpeg -version",
            )
        )
    return steps


def project_next_steps(project: dict[str, Any]) -> list[dict[str, Any]]:
    name = str(project.get("id") or "my-series")
    steps: list[dict[str, Any]] = []
    customization = project.get("customization") or {}
    if not customization.get("ready"):
        missing = customization.get("missing") or []
        first = missing[0] if missing else {}
        steps.append(
            _step(
                "finish_customization",
                "Finish series customization",
                str(first.get("ask") or first.get("detail") or "Complete the missing customization factors."),
                f"agentic-video project check {name}",
                project=name,
                factor=str(first.get("factor") or ""),
            )
        )
    sheets = project.get("character_sheets") or {}
    if sheets.get("required") and sheets.get("ready") is False:
        steps.append(
            _step(
                "add_character_sheets",
                "Add required character sheets",
                str(sheets.get("next_action") or "Check character sheets before production."),
                f"agentic-video project sheets {name} check",
                project=name,
            )
        )
    reels = project.get("reel_reference_status") or {}
    if reels.get("needed") and not (project.get("references") or {}).get("reel_style_ready"):
        awaiting = bool(reels.get("awaiting_muse") or reels.get("status") == "AWAITING_MANUAL_INPUT")
        prompt_ready = bool((reels.get("files") or {}).get("prompt") or reels.get("prompt_exported"))
        if awaiting or prompt_ready:
            steps.append(
                _step(
                    "import_reel_notes",
                    "Import Muse reel-style notes",
                    "Paste the exported prompt into Muse, save the complete reply, then import it. Do not paste a password.",
                    f"agentic-video project reel-reference {name} import --from-file path/to/muse-paste.md",
                    project=name,
                )
            )
        else:
            steps.append(
                _step(
                    "export_reel_prompt",
                    "Export a Muse reel-reference prompt",
                    str(reels.get("next_action") or "Export a Muse prompt, then import the style notes."),
                    f"agentic-video project reel-reference {name} export-prompt",
                    project=name,
                )
            )
    episodes = project.get("episodes") or []
    if not episodes:
        steps.append(
            _step(
                "create_first_episode",
                "Create the first episode",
                "Create an episode folder, then follow the project's authoring mode.",
                f"agentic-video episode create --project {name} --episode ep01",
                project=name,
            )
        )
        return steps
    for episode in episodes:
        episode_id = str(episode.get("id") or "ep01")
        if episode.get("manual_handoff") == "AWAITING_MANUAL_INPUT" or episode.get("state") == "AWAITING_MANUAL_INPUT":
            steps.append(
                _step(
                    "finish_manual_handoff",
                    f"Finish the manual handoff for {episode_id}",
                    "A prompt is waiting for a pasted result. Import that result, then check again. "
                    "A pasted draft is not approval.",
                    f"agentic-video episode check --project {name} --episode {episode_id}",
                    project=name,
                    episode=episode_id,
                )
            )
            continue
        if not episode.get("has_script") or not episode.get("has_storyboard"):
            steps.append(
                _step(
                    "complete_draft",
                    f"Complete the draft for {episode_id}",
                    "A real script and storyboard are required before story QA.",
                    f"agentic-video episode check --project {name} --episode {episode_id}",
                    project=name,
                    episode=episode_id,
                )
            )
            continue
        approvals = episode.get("approvals") or {}
        if not approvals.get("script"):
            steps.append(
                _step(
                    "run_story_qa",
                    f"Run story QA for {episode_id}",
                    "QA must return PASS before human script approval. PASS is not approval.",
                    f"agentic-video episode qa --project {name} --episode {episode_id}",
                    project=name,
                    episode=episode_id,
                )
            )
        elif not approvals.get("preflight"):
            steps.append(
                _step(
                    "plan_episode",
                    f"Discover models and plan {episode_id}",
                    "Set live model IDs, then review the credit estimate before spending approval.",
                    f"agentic-video episode plan --project {name} --episode {episode_id}",
                    project=name,
                    episode=episode_id,
                )
            )
        elif not approvals.get("assets"):
            steps.append(
                _step(
                    "review_assets",
                    f"Review generated assets for {episode_id}",
                    "Stop at the asset gate. Regeneration writes a new version.",
                    "",
                    project=name,
                    episode=episode_id,
                )
            )
        elif not approvals.get("final"):
            steps.append(
                _step(
                    "assemble_review",
                    f"Assemble and review {episode_id}",
                    "Assemble with FFmpeg, validate the output, then stop for final approval.",
                    "",
                    project=name,
                    episode=episode_id,
                )
            )
    if not steps:
        steps.append(
            _step(
                "series_ready",
                "Series is ready for the next approved step",
                "Keep using CLI checks and human gates. This dashboard stays read-only.",
                f"agentic-video project check {name}",
                project=name,
            )
        )
    return steps


def _sample_files(sample: Path) -> list[str]:
    files = []
    for path in sorted(sample.rglob("*")):
        if path.is_file() and path.name != ".gitkeep":
            files.append(str(path.relative_to(sample)).replace("\\", "/"))
    return files


def _binary_status(name: str) -> dict[str, Any]:
    path = shutil.which(name)
    return {"ok": bool(path), "detail": path or f"{name} not found on PATH"}


def _gitignore_status(root: Path) -> tuple[bool, str]:
    try:
        missing = missing_gitignore_entries(root)
    except (OSError, PrivacyError) as exc:
        return False, str(exc)
    if missing:
        return False, "missing: " + ", ".join(missing)
    return True, "ok"


def _step(step_id: str, title: str, detail: str, command: str, **params: str) -> dict[str, Any]:
    payload: dict[str, Any] = {"id": step_id, "title": title, "detail": detail, "command": command}
    cleaned = {key: value for key, value in params.items() if value}
    if cleaned:
        payload["params"] = cleaned
    return payload
