"""agentic-video command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from engine.approvals.gates import approve_gate
from engine.doctor import run_doctor
from engine.episodes import create_episode
from engine.errors import PipelineError
from engine.init_system import initialize
from engine.paths import episode_dir, project_dir, repo_root
from engine.pipeline.assemble import assemble_episode, export_episode
from engine.pipeline.generate import generate_episode, plan_episode
from engine.pipeline.readiness import check_episode_readiness, check_project_customization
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

    ep_plan = episode_sub.add_parser("plan", help="Build a generation plan and credit estimate.")
    _add_episode_ids(ep_plan)
    ep_plan.set_defaults(func=_cmd_episode_plan)

    ep_status = episode_sub.add_parser("status", help="Show persisted episode state.")
    _add_episode_ids(ep_status)
    ep_status.set_defaults(func=_cmd_episode_status)

    ep_approve = episode_sub.add_parser("approve", help="Record a human approval gate.")
    _add_episode_ids(ep_approve)
    ep_approve.add_argument("--gate", required=True, choices=["script", "preflight", "assets", "final"])
    ep_approve.add_argument("--note")
    ep_approve.set_defaults(func=_cmd_episode_approve)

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


def _cmd_project_create(args: argparse.Namespace) -> int:
    path = create_project(args.name)
    print(f"Created private project at {path}")
    print("This directory is Git-ignored. Customize the copied files locally.")
    return 0


def _cmd_project_check(args: argparse.Namespace) -> int:
    report = check_project_customization(project_dir(args.name))
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ready"] else 2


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
    return 0 if report["ready"] else 2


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


def _cmd_episode_status(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    print(json.dumps(load_manifest(episode_path), indent=2))
    return 0


def _cmd_episode_approve(args: argparse.Namespace) -> int:
    _project_path, episode_path = _episode_paths(args)
    manifest = load_manifest(episode_path)
    approve_gate(manifest, args.gate, note=args.note)
    if args.gate == "assets":
        from engine.assets.versioning import mark_selected_approved

        mark_selected_approved(manifest)
    save_manifest(episode_path, manifest)
    print(f"Recorded approval for gate '{args.gate}'. State is now {manifest['state']}.")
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
