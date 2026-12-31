"""Connection and readiness checks for the local dashboard."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.credits.cursor_usage import THRESHOLD_PERCENT, read_cursor_usage
from engine.dashboard.actions import connect_state
from engine.dashboard.guidelines import inspect_setup
from engine.providers.higgsfield.cli_runner import resolve_cli


def inspect_connections(root: Path) -> dict[str, Any]:
    setup = inspect_setup(root)
    tools = setup.get("tools") or {}
    items = [
        _local_item("python", "Python", tools.get("python") or {}, "Always", "python --version"),
        _local_item("ffmpeg", "FFmpeg", tools.get("ffmpeg") or {}, "Assembly", "ffmpeg -version"),
        _local_item("ffprobe", "ffprobe", tools.get("ffprobe") or {}, "Validation", "ffprobe -version"),
        _local_item(
            "gitignore",
            "Git ignore",
            tools.get("gitignore") or {},
            "Privacy",
            "Confirm .gitignore lists workspace/",
        ),
        _local_item(
            "workspace",
            "Private workspace",
            tools.get("workspace") or {},
            "Always",
            "agentic-video init",
        ),
    ]
    items.extend(_higgsfield_items())
    items.append(_cursor_usage_item(root))
    items.extend(_manual_provider_items(root))
    local_ready = bool(setup.get("offline_ready"))
    higgsfield_connection = next(item for item in items if item["id"] == "higgsfield_connection")
    return {
        "local_ready": local_ready,
        "paid_generation_ready": bool(higgsfield_connection.get("ready")),
        "read_only": False,
        "connect": connect_state(root),
        "items": items,
    }


def build_project_readiness(
    project: dict[str, Any],
    connections: dict[str, Any] | None = None,
) -> dict[str, Any]:
    generation = project.get("generation") or {}
    mode = str(generation.get("mode") or "cli")
    models = {
        "image": str(generation.get("image_model") or "").strip(),
        "video": str(generation.get("video_model") or "").strip(),
        "audio": str(generation.get("audio_model") or "").strip(),
    }
    models_ready = all(models.values())
    customization = project.get("customization") or {}
    sheets = project.get("character_sheets") or {}
    reels = project.get("reel_reference_status") or {}
    refs = project.get("references") or {}
    items = [
        _ready_item(
            "customization",
            "Series customization",
            bool(customization.get("ready")),
            "READY" if customization.get("ready") else "BLOCKED",
            "good" if customization.get("ready") else "bad",
            "Customization check is clear."
            if customization.get("ready")
            else "Complete the missing customization factors before planning or generating.",
            f"agentic-video project check {project.get('id')}",
        ),
        _sheet_item(project, sheets),
        _muse_item(project, reels, refs),
        _ready_item(
            "generation_mode",
            "Generation mode",
            mode in {"cli", "manual"},
            mode.upper() if mode in {"cli", "manual"} else "UNSET",
            "good" if mode in {"cli", "manual"} else "bad",
            "CLI generation uses the official Higgsfield CLI."
            if mode == "cli"
            else "Manual generation exports website prompts and imports downloaded files.",
            "",
        ),
        _ready_item(
            "models",
            "Model IDs",
            models_ready,
            "READY" if models_ready else "UNSET",
            "good" if models_ready else "warn",
            _model_detail(models),
            f"agentic-video episode plan --project {project.get('id')} --episode ep01",
        ),
    ]
    if mode == "cli" and connections:
        paid = bool(connections.get("paid_generation_ready"))
        items.append(
            _ready_item(
                "paid_cli_path",
                "Higgsfield CLI path",
                paid,
                "READY" if paid else "NOT_READY",
                "good" if paid else "warn",
                "CLI is installed and the account connection is verified."
                if paid
                else "Paid CLI generation stays blocked until Higgsfield is installed and connected. "
                "Website Unlimited allowances do not apply to CLI or MCP.",
                "higgsfield auth login",
            )
        )
    episodes = project.get("episodes") or []
    if not episodes:
        items.append(
            _ready_item(
                "episodes",
                "Episodes",
                False,
                "MISSING",
                "warn",
                "No episode folder exists yet.",
                f"agentic-video episode create --project {project.get('id')} --episode ep01",
            )
        )
    for episode in episodes:
        items.append(_episode_item(project, episode))
    blocking = [item for item in items if not item.get("ready")]
    return {
        "ready": not blocking,
        "items": items,
        "not_ready": [item["id"] for item in blocking],
    }


def _local_item(
    item_id: str,
    label: str,
    tool: dict[str, Any],
    needed_for: str,
    next_action: str,
) -> dict[str, Any]:
    ok = bool(tool.get("ok"))
    return _ready_item(
        item_id,
        label,
        ok,
        "READY" if ok else "MISSING",
        "good" if ok else "bad",
        str(tool.get("detail") or ""),
        "" if ok else next_action,
        kind="local",
        needed_for=needed_for,
        required=True,
    )


def _higgsfield_items() -> list[dict[str, Any]]:
    cli = resolve_cli()
    cli_item = _ready_item(
        "higgsfield_cli",
        "Higgsfield CLI",
        bool(cli),
        "READY" if cli else "OPTIONAL",
        "good" if cli else "warn",
        cli or "Not installed. Optional until paid CLI generation.",
        "" if cli else "npm install -g @higgsfield/cli",
        kind="service",
        needed_for="Paid CLI generation",
        required=False,
    )
    if not cli:
        connection = _ready_item(
            "higgsfield_connection",
            "Higgsfield connection",
            False,
            "UNTESTED",
            "warn",
            "UNTESTED until the official CLI is installed and higgsfield auth login succeeds. "
            "Cursor Marketplace connection is a separate path and is not visible here.",
            "Install the official Higgsfield CLI, then run higgsfield auth login. "
            "Do not paste a password.",
            kind="service",
            needed_for="Paid CLI generation",
            required=False,
        )
        return [cli_item, connection]
    try:
        from engine.providers.higgsfield.adapter import HiggsfieldCLIProvider

        status = HiggsfieldCLIProvider().check_connection()
        verified = status.status == "VERIFIED"
        connection = _ready_item(
            "higgsfield_connection",
            "Higgsfield connection",
            verified,
            status.status,
            "good" if verified else "warn",
            f"{status.status}: {status.detail}",
            "" if verified else "Run higgsfield auth login and select a billing workspace. Do not paste a password.",
            kind="service",
            needed_for="Paid CLI generation",
            required=False,
        )
    except Exception as exc:  # noqa: BLE001 - dashboard must stay readable
        connection = _ready_item(
            "higgsfield_connection",
            "Higgsfield connection",
            False,
            "UNKNOWN",
            "warn",
            str(exc),
            "Run agentic-video doctor. Do not paste a password.",
            kind="service",
            needed_for="Paid CLI generation",
            required=False,
        )
    return [cli_item, connection]


def _cursor_usage_item(root: Path) -> dict[str, Any]:
    usage = read_cursor_usage(root=root)
    status = str(usage.get("status") or "UNKNOWN")
    percent = usage.get("percent_used")
    if status != "KNOWN" or not isinstance(percent, (int, float)):
        return _ready_item(
            "cursor_other_models",
            "Cursor Other Models usage",
            False,
            "UNKNOWN",
            "warn",
            str(usage.get("detail") or "Usage is UNKNOWN. UNKNOWN is not below 50%."),
            "Open Cursor Settings or the usage dashboard, then record the Other Models percent.",
            kind="budget",
            needed_for="Third-party Cursor model calls",
            required=True,
        )
    over = float(percent) > THRESHOLD_PERCENT
    return _ready_item(
        "cursor_other_models",
        "Cursor Other Models usage",
        not over,
        "OVER_THRESHOLD" if over else "READY",
        "bad" if over else "good",
        f"{percent:.1f}% of the Other Models pool is used. The gate is {THRESHOLD_PERCENT:.0f}% consumed.",
        "Pause and choose Cursor or a manual Claude handoff." if over else "",
        kind="budget",
        needed_for="Third-party Cursor model calls",
        required=True,
    )


def _manual_provider_items(root: Path) -> list[dict[str, Any]]:
    confirmed = (connect_state(root).get("confirmed") or {})
    return [
        _manual_item(
            "muse",
            "Muse",
            bool(confirmed.get("muse")),
            "Muse login stays on https://muse.ai/. The dashboard never asks for a password.",
            "Open Muse, finish the official login, then confirm it on this dashboard.",
        ),
        _manual_item(
            "claude",
            "Claude",
            bool(confirmed.get("claude")),
            "Claude login stays on https://claude.ai/. External authoring still uses a pasted JSON response.",
            "Open Claude, finish the official login, then confirm it on this dashboard.",
        ),
        _manual_item(
            "instagram",
            "Instagram",
            bool(confirmed.get("instagram")),
            "Instagram login stays in the official Instagram or Muse account flow. "
            "The dashboard never asks for a password.",
            "Connect Instagram in Muse with the official account flow, then confirm it here.",
        ),
    ]


def _manual_item(item_id: str, label: str, confirmed: bool, detail: str, next_action: str) -> dict[str, Any]:
    return _ready_item(
        item_id,
        label,
        confirmed,
        "USER_CONFIRMED" if confirmed else "MANUAL",
        "good" if confirmed else "warn",
        detail
        if not confirmed
        else (
            f"{detail} Official login was confirmed in this browser. "
            "A later paste is still required for notes or a draft."
        ),
        "" if confirmed else next_action,
        kind="manual",
        needed_for="Official account handoff",
        required=False,
    )


def _sheet_item(project: dict[str, Any], sheets: dict[str, Any]) -> dict[str, Any]:
    required = bool(sheets.get("required") or project.get("character_references_required"))
    if not required:
        return _ready_item(
            "character_sheets",
            "Character sheets",
            True,
            "OPTIONAL",
            "good",
            str(sheets.get("next_action") or "Character sheets are not required for this project."),
            "",
        )
    ready = sheets.get("ready") is True
    return _ready_item(
        "character_sheets",
        "Character sheets",
        ready,
        "READY" if ready else "MISSING",
        "good" if ready else "warn",
        str(sheets.get("next_action") or sheets.get("error") or "Check character sheets before production."),
        f"agentic-video project sheets {project.get('id')} check",
    )


def _muse_item(project: dict[str, Any], reels: dict[str, Any], refs: dict[str, Any]) -> dict[str, Any]:
    if not reels.get("needed"):
        return _ready_item(
            "muse_notes",
            "Muse reel notes",
            True,
            "OPTIONAL",
            "good",
            "Reel references are optional until this series lists pages or sets reel_reference.required.",
            "",
        )
    if refs.get("reel_style_ready"):
        return _ready_item(
            "muse_notes",
            "Muse reel notes",
            True,
            "READY",
            "good",
            "Imported Muse notes are present.",
            f"agentic-video project reel-reference {project.get('id')} check",
        )
    awaiting = bool(reels.get("awaiting_muse") or reels.get("status") == "AWAITING_MANUAL_INPUT")
    status = "WAITING_FOR_HUMAN" if awaiting else "MISSING"
    return _ready_item(
        "muse_notes",
        "Muse reel notes",
        False,
        status,
        "warn",
        str(reels.get("next_action") or "Export a Muse prompt, then import the style notes."),
        (
            f"agentic-video project reel-reference {project.get('id')} import --from-file path/to/muse-paste.md"
            if awaiting
            else f"agentic-video project reel-reference {project.get('id')} export-prompt"
        ),
    )


def _episode_item(project: dict[str, Any], episode: dict[str, Any]) -> dict[str, Any]:
    episode_id = str(episode.get("id") or "ep01")
    state = str(episode.get("state") or "UNKNOWN")
    handoff = episode.get("manual_handoff")
    approvals = episode.get("approvals") or {}
    has_script = bool(episode.get("has_script"))
    has_storyboard = bool(episode.get("has_storyboard"))
    if handoff == "AWAITING_MANUAL_INPUT" or state == "AWAITING_MANUAL_INPUT":
        ready = False
        status = "WAITING_FOR_HUMAN"
        tone = "warn"
        detail = "A prompt is waiting for a pasted result. A pasted draft is not approval."
        command = f"agentic-video episode next --project {project.get('id')} --episode {episode_id}"
    elif not has_script or not has_storyboard:
        ready = False
        status = "DRAFT_INCOMPLETE"
        tone = "warn"
        detail = "A real script and storyboard are required before story QA."
        command = f"agentic-video episode check --project {project.get('id')} --episode {episode_id}"
    elif not approvals.get("script"):
        ready = False
        status = "AWAITING_SCRIPT_APPROVAL"
        tone = "warn"
        detail = "Story QA and human script approval are still required. PASS is not approval."
        command = f"agentic-video episode qa --project {project.get('id')} --episode {episode_id}"
    elif not approvals.get("final"):
        ready = False
        status = "IN_PRODUCTION"
        tone = "warn"
        detail = (
            f"State {state}. Approvals: script yes, "
            f"preflight {'yes' if approvals.get('preflight') else 'no'}, "
            f"assets {'yes' if approvals.get('assets') else 'no'}, final no."
        )
        command = f"agentic-video episode next --project {project.get('id')} --episode {episode_id}"
    else:
        ready = True
        status = "READY"
        tone = "good"
        detail = f"State {state}. Final approval is recorded. Export still requires output validation."
        command = f"agentic-video episode status --project {project.get('id')} --episode {episode_id}"
    stage = episode.get("stage") or ""
    extra = f" Stage {stage}." if stage else ""
    handoff_text = f" Handoff {handoff}." if handoff else ""
    return _ready_item(
        f"episode:{episode_id}",
        f"Episode {episode_id}",
        ready,
        status,
        tone,
        f"{detail}{extra}{handoff_text}".strip(),
        command,
    )


def _model_detail(models: dict[str, str]) -> str:
    parts = [f"{name}={'set' if value else 'unset'}" for name, value in models.items()]
    return "Live model IDs: " + ", ".join(parts) + ". Do not invent IDs."


def _ready_item(
    item_id: str,
    label: str,
    ready: bool,
    status: str,
    tone: str,
    detail: str,
    next_action: str,
    *,
    kind: str = "project",
    needed_for: str = "",
    required: bool = True,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "label": label,
        "kind": kind,
        "needed_for": needed_for,
        "required": required,
        "ready": bool(ready),
        "status": status,
        "tone": tone,
        "detail": detail,
        "next_action": next_action,
    }
