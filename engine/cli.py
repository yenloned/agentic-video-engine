"""agentic-video command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from engine.approvals.gates import approve_gate, reject_gate
from engine.credits.cursor_usage import read_cursor_usage, write_usage_snapshot
from engine.doctor import run_doctor
from engine.episodes import create_episode
from engine.errors import ApprovalError, PipelineError, ValidationError
from engine.init_system import initialize
from engine.paths import episode_dir, project_dir, repo_root
from engine.pipeline.assemble import assemble_episode, export_episode
from engine.pipeline.authoring import external_needs_new_story, is_external_authoring
from engine.pipeline.character_sheets import (
    approve_character_sheet,
    approve_sheet_spend,
    generate_character_sheets,
    inspect_character_sheets,
    plan_character_sheets,
    request_sheet_regen,
)
from engine.pipeline.external_handoff import (
    export_claude_prompt,
    export_correction_prompt,
    import_claude_response,
    record_unimported_candidate,
)
from engine.pipeline.generate import generate_episode, plan_episode
from engine.pipeline.handoff import (
    mark_review_and_tests,
    record_usage_check,
    resume_pasted_draft,
    resume_pasted_review,
    start_manual_handoff,
)
from engine.pipeline.model_gate import consume_batch_slot, evaluate_model_gate, matching_batch_slot
from engine.pipeline.readiness import (
    check_episode_readiness,
    check_project_customization,
    episode_needs_writing,
)
from engine.pipeline.reel_reference import (
    export_muse_prompt,
    import_muse_notes,
    inspect_reel_reference,
    load_reel_reference_config,
    reel_reference_needed,
)
from engine.pipeline.regenerate import prepare_regeneration
from engine.projects import create_project, list_projects
from engine.providers import get_provider
from engine.state.manifest_store import load_manifest, save_manifest


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except PipelineError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return 130


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentic-video",
        description="Agent-driven video production pipeline with private projects and approval gates.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    init_p = sub.add_parser("init", help="Create the private workspace and run local checks.")
    init_p.set_defaults(func=_cmd_init)

    doctor_p = sub.add_parser("doctor", help="Check Python, FFmpeg, Git ignore rules, and Higgsfield CLI.")
    doctor_p.set_defaults(func=_cmd_doctor)

    usage_p = sub.add_parser("cursor-usage", help="Read the third-party Cursor model usage pool.")
    usage_p.add_argument("--percent", type=float, help="Record a user-reported Other Models consumed percent.")
    usage_p.set_defaults(func=_cmd_cursor_usage)

    dash_p = sub.add_parser("dashboard", help="Open a local dashboard of the private workspace.")
    dash_p.add_argument("--host", default="127.0.0.1")
    dash_p.add_argument("--port", type=int, default=8765)
    dash_p.add_argument("--no-browser", action="store_true")
    dash_p.set_defaults(func=_cmd_dashboard)

    project = sub.add_parser("project", help="Manage private creative projects.")
    project_sub = project.add_subparsers(dest="project_command", required=True)
    create_p = project_sub.add_parser("create", help="Create a private project from public templates.")
    create_p.add_argument("name")
    create_p.set_defaults(func=_cmd_project_create)
    list_p = project_sub.add_parser("list", help="List private creative projects.")
    list_p.set_defaults(func=_cmd_project_list)
    check_p = project_sub.add_parser("check", help="Check whether private project customization is complete.")
    check_p.add_argument("name")
    check_p.set_defaults(func=_cmd_project_check)
    sheets_p = project_sub.add_parser("sheets", help="Check, plan, generate, or review character sheets.")
    sheets_p.add_argument("name")
    sheets_p.add_argument(
        "action",
        nargs="?",
        default="check",
        choices=["check", "plan", "approve-spend", "generate", "approve", "regen"],
    )
    sheets_p.add_argument("--character")
    sheets_p.add_argument("--note", default="")
    sheets_p.add_argument("--rewrite-description")
    sheets_p.add_argument("--execute", action="store_true")
    sheets_p.add_argument("--confirm-spend", action="store_true")
    sheets_p.set_defaults(func=_cmd_project_sheets)
    reel_p = project_sub.add_parser(
        "reel-reference",
        help="Export a Muse prompt or import Instagram reel-style notes.",
    )
    reel_p.add_argument("name")
    reel_p.add_argument(
        "action",
        nargs="?",
        default="check",
        choices=["check", "export-prompt", "import"],
    )
    reel_p.add_argument("--page", action="append", default=[])
    reel_p.add_argument("--url", action="append", default=[])
    reel_p.add_argument("--from-file", type=Path)
    reel_p.set_defaults(func=_cmd_project_reel_reference)

    episode = sub.add_parser("episode", help="Episode production workflow.")
    episode_sub = episode.add_subparsers(dest="episode_command", required=True)

    ep_create = episode_sub.add_parser("create", help="Create an episode in DRAFT.")
    _add_episode_ids(ep_create)
    ep_create.add_argument("--script", type=Path)
    ep_create.add_argument("--storyboard", type=Path)
    ep_create.set_defaults(func=_cmd_episode_create)

    ep_check = episode_sub.add_parser("check", help="Check whether episode customization is complete.")
    _add_episode_ids(ep_check)
    ep_check.set_defaults(func=_cmd_episode_check)

    ep_qa = episode_sub.add_parser("qa", help="Run story logic, comedy, and continuity quality gates.")
    _add_episode_ids(ep_qa)
    ep_qa.set_defaults(func=_cmd_episode_qa)

    ep_plan = episode_sub.add_parser("plan", help="Build a generation plan and credit estimate.")
    _add_episode_ids(ep_plan)
    ep_plan.set_defaults(func=_cmd_episode_plan)

    next_p = sub.add_parser("next", help="Show the next legal production task from persisted state.")
    next_p.add_argument("--project")
    next_p.add_argument("--episode")
    next_p.add_argument("--execute", action="store_true")
    next_p.set_defaults(func=_cmd_next)

    ep_status = episode_sub.add_parser("status", help="Show persisted episode state.")
    _add_episode_ids(ep_status)
    ep_status.set_defaults(func=_cmd_episode_status)

    ep_next = episode_sub.add_parser("next", help="Show or execute the next legal episode task.")
    _add_episode_ids(ep_next)
    ep_next.add_argument("--execute", action="store_true")
    ep_next.set_defaults(func=_cmd_episode_next)

    ep_approve = episode_sub.add_parser("approve", help="Record a human approval gate.")
    _add_episode_ids(ep_approve)
    ep_approve.add_argument("--gate", required=True, choices=["script", "preflight", "assets", "final"])
    ep_approve.add_argument("--note")
    ep_approve.set_defaults(func=_cmd_episode_approve)

    ep_reject = episode_sub.add_parser("reject", help="Record REJECT or REQUEST_REVISION for a gate.")
    _add_episode_ids(ep_reject)
    ep_reject.add_argument("--gate", required=True, choices=["script", "preflight", "assets", "final"])
    ep_reject.add_argument("--decision", required=True, choices=["REJECT", "REQUEST_REVISION"])
    ep_reject.add_argument("--note", required=True)
    ep_reject.set_defaults(func=_cmd_episode_reject)

    ep_import_asset = episode_sub.add_parser("import-asset", help="Import a manually generated media file.")
    _add_episode_ids(ep_import_asset)
    ep_import_asset.add_argument("--shot", required=True)
    ep_import_asset.add_argument("--kind", required=True, choices=["image", "video", "audio"])
    ep_import_asset.add_argument("--from-file", type=Path, required=True)
    ep_import_asset.add_argument("--new-attempt", action="store_true")
    ep_import_asset.set_defaults(func=_cmd_episode_import_asset)

    ep_generate = episode_sub.add_parser("generate", help="Generate approved assets. Dry-run by default.")
    _add_episode_ids(ep_generate)
    ep_generate.add_argument("--execute", action="store_true")
    ep_generate.add_argument("--confirm-spend", action="store_true")
    ep_generate.add_argument("--resume", action="store_true")
    ep_generate.set_defaults(func=_cmd_episode_generate)

    ep_assemble = episode_sub.add_parser("assemble", help="Assemble the episode with FFmpeg.")
    _add_episode_ids(ep_assemble)
    ep_assemble.set_defaults(func=_cmd_episode_assemble)

    ep_regen = episode_sub.add_parser("regenerate", help="Prepare targeted regeneration for one shot.")
    _add_episode_ids(ep_regen)
    ep_regen.add_argument("--shot", required=True)
    ep_regen.set_defaults(func=_cmd_episode_regenerate)

    ep_export = episode_sub.add_parser("export", help="Export the approved final MP4.")
    _add_episode_ids(ep_export)
    ep_export.add_argument("--output", type=Path)
    ep_export.set_defaults(func=_cmd_episode_export)

    ep_delegate = episode_sub.add_parser("delegate", help="Gate a third-party model write, revise, or review.")
    _add_episode_ids(ep_delegate)
    ep_delegate.add_argument("--task", required=True, choices=["write", "revise", "review"])
    ep_delegate.add_argument("--model", required=True)
    ep_delegate.add_argument("--estimate-percent", type=float)
    ep_delegate.add_argument("--decision", choices=["A", "B"])
    ep_delegate.add_argument("--findings", default="")
    ep_delegate.set_defaults(func=_cmd_episode_delegate)

    ep_batch = episode_sub.add_parser(
        "batch-record",
        help="Record one completed call against an approved UNKNOWN usage batch.",
    )
    _add_episode_ids(ep_batch)
    ep_batch.add_argument("--task", required=True, choices=["write", "revise", "review"])
    ep_batch.add_argument("--model", required=True)
    ep_batch.set_defaults(func=_cmd_episode_batch_record)

    ep_resume = episode_sub.add_parser("resume", help="Validate a pasted manual draft or review.")
    _add_episode_ids(ep_resume)
    ep_resume.add_argument("--from-file", type=Path, required=True)
    ep_resume.add_argument("--kind", choices=["draft", "review"], default="draft")
    ep_resume.set_defaults(func=_cmd_episode_resume)

    ep_export_prompt = episode_sub.add_parser(
        "export-prompt",
        help="Export a standalone Claude prompt for an external-author project.",
    )
    _add_episode_ids(ep_export_prompt)
    ep_export_prompt.add_argument("--mode", choices=["NEW_EPISODE", "REVISE_EPISODE"])
    ep_export_prompt.add_argument("--findings", default="")
    ep_export_prompt.add_argument("--constraints", default="")
    ep_export_prompt.add_argument(
        "--blank",
        default="",
        help="Optional user-supplied story or topic. Leave empty to keep [BLANK] in the prompt.",
    )
    ep_export_prompt.add_argument("--correction", action="store_true")
    ep_export_prompt.set_defaults(func=_cmd_episode_export_prompt)

    ep_import = episode_sub.add_parser(
        "import-response",
        help="Validate a Claude JSON response and write an unapproved draft.",
    )
    _add_episode_ids(ep_import)
    ep_import.add_argument("--from-file", type=Path, required=True)
    ep_import.set_defaults(func=_cmd_episode_import_response)

    ep_ledger = episode_sub.add_parser(
        "ledger-record",
        help="Record a Claude candidate in the private ledger without importing it as a draft.",
    )
    ep_ledger.add_argument("--project", required=True)
    ep_ledger.add_argument("--from-file", type=Path, required=True)
    ep_ledger.set_defaults(func=_cmd_episode_ledger_record)

    ep_ready = episode_sub.add_parser("review-ready", help="Record review and test completion without approving.")
    _add_episode_ids(ep_ready)
    ep_ready.add_argument("--tests-passed", action="store_true")
    ep_ready.set_defaults(func=_cmd_episode_review_ready)
    return parser


def _add_episode_ids(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", required=True)


def _cmd_init(_args: argparse.Namespace) -> int:
    result = initialize()
    print(json.dumps(result, indent=2))
    return 0 if result["doctor"]["offline_ready"] else 1


def _cmd_doctor(_args: argparse.Namespace) -> int:
    result = run_doctor()
    print(json.dumps(result, indent=2))
    return 0 if result["offline_ready"] else 1


def _cmd_dashboard(args: argparse.Namespace) -> int:
    from engine.dashboard.server import serve_dashboard

    server = serve_dashboard(host=args.host, port=args.port, open_browser=not args.no_browser)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Dashboard stopped.")
    finally:
        server.server_close()
    return 0


def _cmd_cursor_usage(args: argparse.Namespace) -> int:
    if args.percent is not None:
        result = write_usage_snapshot(args.percent, source="cli_user_reported")
    else:
        result = read_cursor_usage()
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "KNOWN" else 2


def _cmd_project_create(args: argparse.Namespace) -> int:
    path = create_project(args.name)
    print(f"Created private project at {path}")
    print("This directory is Git-ignored. Customize the copied files locally.")
    return 0


def _cmd_project_check(args: argparse.Namespace) -> int:
    project_path = project_dir(args.name)
    report = check_project_customization(project_path)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    config = load_reel_reference_config(project_path)
    if not report["ready"] and reel_reference_needed(config) and config["pages"]:
        notes_missing = any(item["factor"] == "reel_style" for item in report["missing"])
        if notes_missing:
            exported = export_muse_prompt(project_path)
            print("--- MUSE HANDOFF PROMPT ---")
            print(exported["prompt"])
            print(exported["footer"])
            print(f"Prompt written to {exported['prompt_path']}")
    return 0 if report["ready"] else 2


def _cmd_project_sheets(args: argparse.Namespace) -> int:
    project_path = project_dir(args.name)
    if args.action == "check":
        report = inspect_character_sheets(project_path)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ready"] else 2
    if args.action == "plan":
        report = plan_character_sheets(project_path, _optional_provider())
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report.get("estimate_reliable") else 2
    if args.action == "approve-spend":
        print(json.dumps(approve_sheet_spend(project_path), indent=2, ensure_ascii=False))
        return 0
    if args.action == "generate":
        provider = get_provider()
        report = generate_character_sheets(
            project_path,
            provider,
            execute=args.execute,
            confirm_spend=args.confirm_spend,
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if not args.character:
        raise ApprovalError("This sheet action needs --character.")
    if args.action == "approve":
        report = approve_character_sheet(project_path, args.character)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    report = request_sheet_regen(
        project_path,
        args.character,
        note=args.note,
        rewrite_description=args.rewrite_description,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def _cmd_project_reel_reference(args: argparse.Namespace) -> int:
    project_path = project_dir(args.name)
    if args.action == "check":
        report = inspect_reel_reference(project_path)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if not report["ready"] and report["needed"]:
            config = load_reel_reference_config(project_path)
            if config["pages"] or args.page or args.url:
                exported = export_muse_prompt(
                    project_path,
                    pages=args.page,
                    urls=args.url,
                )
                print("--- MUSE HANDOFF PROMPT ---")
                print(exported["prompt"])
                print(exported["footer"])
                print(f"Prompt written to {exported['prompt_path']}")
        return 0 if report["ready"] or not report["needed"] else 2
    if args.action == "export-prompt":
        exported = export_muse_prompt(project_path, pages=args.page, urls=args.url)
        print(json.dumps({key: exported[key] for key in exported if key != "prompt"}, indent=2, ensure_ascii=False))
        print(exported["prompt"])
        return 0
    if not args.from_file:
        raise ValidationError("reel-reference import needs --from-file.")
    result = import_muse_notes(project_path, args.from_file.read_text(encoding="utf-8"))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_project_list(_args: argparse.Namespace) -> int:
    names = list_projects()
    if not names:
        print("No private projects yet.")
        return 0
    for name in names:
        print(name)
    return 0


def _cmd_episode_create(args: argparse.Namespace) -> int:
    path = create_episode(
        args.project,
        args.episode,
        script_path=args.script,
        storyboard_path=args.storyboard,
    )
    print(f"Created episode at {path}")
    return 0


def _cmd_episode_check(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    report = check_episode_readiness(project_path, episode_path, require_models=True)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    reel_missing = any(item["factor"] in {"reel_style", "reel_reference_pages"} for item in report["missing"])
    if reel_missing:
        config = load_reel_reference_config(project_path)
        if config["pages"]:
            exported = export_muse_prompt(project_path)
            print("--- MUSE HANDOFF PROMPT ---")
            print(exported["prompt"])
            print(exported["footer"])
            print(f"Prompt written to {exported['prompt_path']}")
        return 2
    if episode_needs_writing(episode_path) or external_needs_new_story(project_path, episode_path):
        if is_external_authoring(project_path):
            exported = export_claude_prompt(project_path, episode_path, mode="NEW_EPISODE")
            print("--- CLAUDE HANDOFF PROMPT ---")
            print(exported["prompt"])
            print(f"Prompt written to {exported['prompt_path']}")
        else:
            handoff = start_manual_handoff(
                project_path,
                episode_path,
                task="write",
                model="claude",
                usage=read_cursor_usage(),
            )
            print("--- CLAUDE HANDOFF PROMPT ---")
            print(handoff["prompt"])
    elif (episode_path / "script.md").is_file():
        from engine.pipeline.story_qa import run_story_qa

        qa = run_story_qa(project_path, episode_path)
        print("--- STORY QA ---")
        print(json.dumps({"verdict": qa.get("verdict"), "stages": qa.get("stages")}, indent=2, ensure_ascii=False))
        if qa.get("verdict") != "PASS":
            return 2
    return 0 if report["ready"] else 2


def _cmd_episode_qa(args: argparse.Namespace) -> int:
    from engine.pipeline.story_qa import run_story_qa

    project_path, episode_path = _episode_paths(args)
    report = run_story_qa(project_path, episode_path)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report.get("verdict") == "PASS" else 2


def _cmd_episode_plan(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    provider = _optional_provider()
    plan = plan_episode(project_path, episode_path, provider)
    print(json.dumps(plan, indent=2))
    if not plan["estimate_reliable"]:
        print(
            "Reliable credit estimate unavailable. Spending approval and paid generation are blocked.",
            file=sys.stderr,
        )
        return 2
    return 0


def _cmd_next(args: argparse.Namespace) -> int:
    from engine.pipeline.workflow import execute_next, inspect_episode, inspect_workspace

    if args.project and args.episode:
        project_path, episode_path = project_dir(args.project), episode_dir(args.project, args.episode)
        payload = (
            execute_next(project_path, episode_path, root=repo_root())
            if args.execute
            else inspect_episode(project_path, episode_path, root=repo_root())
        )
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    if args.execute:
        raise ValidationError("`agentic-video next --execute` needs --project and --episode.")
    print(json.dumps(inspect_workspace(repo_root()), indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_next(args: argparse.Namespace) -> int:
    from engine.pipeline.workflow import execute_next, inspect_episode

    project_path, episode_path = _episode_paths(args)
    payload = (
        execute_next(project_path, episode_path, root=repo_root())
        if args.execute
        else inspect_episode(project_path, episode_path, root=repo_root())
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_status(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    print(json.dumps(load_manifest(episode_path), indent=2))
    return 0


def _cmd_episode_approve(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    manifest = load_manifest(episode_path)
    approve_gate(manifest, args.gate, note=args.note, episode_path=episode_path)
    if args.gate == "assets":
        from engine.assets.versioning import mark_selected_approved

        mark_selected_approved(manifest)
    save_manifest(episode_path, manifest)
    print(f"Recorded approval for gate '{args.gate}'. State is now {manifest['state']}.")
    return 0


def _cmd_episode_reject(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    manifest = load_manifest(episode_path)
    reject_gate(
        manifest,
        args.gate,
        decision=args.decision,
        note=args.note,
        episode_path=episode_path,
    )
    save_manifest(episode_path, manifest)
    print(f"Recorded {args.decision} for gate '{args.gate}'. State is now {manifest['state']}.")
    return 0


def _cmd_episode_import_asset(args: argparse.Namespace) -> int:
    from engine.pipeline.manual_media import import_manual_asset

    project_path, episode_path = _episode_paths(args)
    result = import_manual_asset(
        project_path,
        episode_path,
        shot_id=args.shot,
        kind=args.kind,
        source=args.from_file,
        new_attempt=args.new_attempt,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_generate(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    provider = get_provider()
    result = generate_episode(
        project_path,
        episode_path,
        provider,
        execute=args.execute,
        confirm_spend=args.confirm_spend,
        resume=args.resume,
    )
    print(json.dumps(result, indent=2))
    return 0


def _cmd_episode_assemble(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    output = assemble_episode(project_path, episode_path, root=repo_root())
    print(f"Assembled {output}")
    return 0


def _cmd_episode_regenerate(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    plan = prepare_regeneration(
        project_path, episode_path, args.shot, _optional_provider()
    )
    print(json.dumps(plan, indent=2))
    return 0 if plan["estimate_reliable"] else 2


def _cmd_episode_delegate(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    if is_external_authoring(project_path) and args.task in {"write", "revise"}:
        if args.decision == "A":
            raise ApprovalError(
                "This project uses external authoring. Cursor cannot write or revise the story. "
                "Export a standalone Claude prompt instead."
            )
        mode = "NEW_EPISODE" if args.task == "write" else "REVISE_EPISODE"
        exported = export_claude_prompt(
            project_path,
            episode_path,
            mode=mode,
            findings=args.findings,
        )
        print(exported["prompt"])
        return 0
    manifest = load_manifest(episode_path)
    revision = f"v{int(manifest.get('script_version') or 1):03d}"
    usage = read_cursor_usage()
    gate = evaluate_model_gate(
        model=args.model,
        task=args.task,
        revision=revision,
        episode_id=args.episode,
        usage=usage,
        estimate_percent=args.estimate_percent,
        decision=args.decision,
        approval={
            "model": args.model,
            "task": args.task,
            "revision": revision,
            "episode_id": args.episode,
            "limit": 1,
            "used": 0,
        }
        if args.decision == "A"
        else None,
        batch=manifest.get("model_batch_approval"),
    )
    if gate["route"] == "ask":
        record_usage_check(manifest, gate)
        save_manifest(episode_path, manifest)
        print(json.dumps(gate, indent=2, ensure_ascii=False))
        print(gate["question"])
        return 2
    if gate["route"] == "manual" or args.decision == "B":
        handoff = start_manual_handoff(
            project_path,
            episode_path,
            task=args.task,
            model=args.model,
            usage=usage,
            estimate_percent=args.estimate_percent,
            findings=args.findings,
        )
        print(handoff["prompt"])
        return 0
    record_usage_check(manifest, gate)
    if gate.get("batch"):
        manifest["model_batch_approval"] = gate["batch"]
    save_manifest(episode_path, manifest)
    print(json.dumps({"route": "cursor", "model_calls": 0, **gate}, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_batch_record(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    manifest = load_manifest(episode_path)
    batch = manifest.get("model_batch_approval")
    slot = matching_batch_slot(batch, model=args.model, task=args.task) if batch else None
    if not batch or not slot:
        raise ApprovalError("No approved batch slot remains for this model and task.")
    manifest["model_batch_approval"] = consume_batch_slot(
        batch, slot, model=args.model, task=args.task
    )
    save_manifest(episode_path, manifest)
    print(json.dumps(manifest["model_batch_approval"], indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_resume(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    pasted = args.from_file.read_text(encoding="utf-8")
    if args.kind == "review":
        result = resume_pasted_review(episode_path, pasted)
    elif is_external_authoring(project_path):
        result = import_claude_response(project_path, episode_path, pasted)
    else:
        result = resume_pasted_draft(project_path, episode_path, pasted)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_export_prompt(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    if args.correction:
        error_path = episode_path / "handoff" / "last-import-error.json"
        error = args.findings
        if error_path.is_file():
            stored = json.loads(error_path.read_text(encoding="utf-8"))
            error = str(stored.get("error") or error or "The previous response failed validation.")
        exported = export_correction_prompt(
            project_path,
            episode_path,
            error=error or "The previous response failed validation.",
        )
    else:
        if not args.mode:
            raise ValidationError(
                "export-prompt needs --mode NEW_EPISODE or REVISE_EPISODE unless --correction is set."
            )
        exported = export_claude_prompt(
            project_path,
            episode_path,
            mode=args.mode,
            findings=args.findings,
            user_constraints=args.constraints,
            blank=args.blank,
        )
    print(json.dumps({key: exported[key] for key in exported if key != "prompt"}, indent=2, ensure_ascii=False))
    print(exported["prompt"])
    return 0


def _cmd_episode_import_response(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    try:
        result = import_claude_response(project_path, episode_path, args.from_file.read_text(encoding="utf-8"))
    except ValidationError as exc:
        print(f"error: {exc}", file=sys.stderr)
        correction = export_correction_prompt(project_path, episode_path, error=str(exc))
        print(json.dumps({key: correction[key] for key in correction if key != "prompt"}, indent=2, ensure_ascii=False))
        print(correction["prompt"])
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_ledger_record(args: argparse.Namespace) -> int:
    result = record_unimported_candidate(
        project_dir(args.project),
        args.from_file.read_text(encoding="utf-8"),
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def _cmd_episode_review_ready(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    result = mark_review_and_tests(episode_path, tests_passed=args.tests_passed)
    print(json.dumps(result, indent=2))
    return 0 if result["ready_for_human_review"] else 2


def _cmd_episode_export(args: argparse.Namespace) -> int:
    project_path, episode_path = _episode_paths(args)
    output = export_episode(project_path, episode_path, args.output)
    print(f"Exported {output}")
    return 0


def _episode_paths(args: argparse.Namespace) -> tuple[Path, Path]:
    return project_dir(args.project), episode_dir(args.project, args.episode)


def _optional_provider():
    try:
        return get_provider()
    except Exception:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
