from __future__ import annotations

from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate, reject_gate
from engine.cli import main
from engine.errors import ApprovalError, ValidationError
from engine.pipeline.manual_media import import_manual_asset, missing_manual_assets, plan_manual_production
from engine.pipeline.workflow import execute_next, next_action
from engine.state.manifest_store import load_manifest, save_manifest
from tests.conftest import make_color_clip, make_tone, run_ffmpeg
from tests.helpers import make_ready_project


def _manual_ready(repo: Path) -> tuple[Path, Path]:
    project, episode = make_ready_project(repo)
    config_path = project / "project.yaml"
    text = config_path.read_text(encoding="utf-8")
    text = text.replace("width: 1080", "width: 320").replace("height: 1920", "height: 568")
    config_path.write_text(text, encoding="utf-8")
    from engine.io_utils import read_yaml, write_yaml

    config = read_yaml(config_path)
    config["generation"]["mode"] = "manual"
    write_yaml(config_path, config)
    return project, episode


def _still(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-f", "lavfi", "-i", "color=c=red:s=320x568", "-frames:v", "1", str(path)])
    return path


def test_next_action_waits_for_script_approval(repo: Path) -> None:
    project, episode = make_ready_project(repo)
    action = next_action(project, episode)
    assert action["id"] == "approve_script"
    assert action["execute"] is False
    executed = execute_next(project, episode)
    assert executed["paused"] is True
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False


def test_stage_and_status_are_persisted(repo: Path) -> None:
    _project, episode = make_ready_project(repo)
    manifest = load_manifest(episode)
    assert manifest["stage"] == "STORY_DEVELOPMENT"
    assert manifest["status"] in {"READY", "WAITING_FOR_APPROVAL"}
    save_manifest(episode, manifest)
    reloaded = load_manifest(episode)
    assert reloaded["stage"]
    assert reloaded["status"]


def test_revision_request_keeps_previous_approval_open(repo: Path) -> None:
    _project, episode = make_ready_project(repo)
    manifest = load_manifest(episode)
    reject_gate(
        manifest,
        "script",
        decision="REQUEST_REVISION",
        note="Shot 1 does not show why the courier waits.",
        episode_path=episode,
    )
    save_manifest(episode, manifest)
    reloaded = load_manifest(episode)
    assert reloaded["approvals"]["script"]["approved"] is False
    assert reloaded["approvals"]["script"]["decision"] == "REQUEST_REVISION"
    assert reloaded["approval_log"][-1]["feedback"].startswith("Shot 1")
    assert reloaded["state"] == "DRAFT"


def test_manual_plan_import_and_missing_assets(repo: Path) -> None:
    project, episode = _manual_ready(repo)
    manifest = load_manifest(episode)
    approve_gate(manifest, "script", episode_path=episode)
    save_manifest(episode, manifest)

    plan = plan_manual_production(project, episode)
    assert plan["estimate_reliable"] is False
    assert plan["estimate_source"] == "manual_website"
    assert plan["tasks"]
    assert Path(plan["tasks"][0]["path"]).is_file()

    with pytest.raises(ApprovalError):
        import_manual_asset(
            project,
            episode,
            shot_id="shot-001",
            kind="video",
            source=make_color_clip(repo / "clip.mp4", "red"),
        )

    manifest = load_manifest(episode)
    approve_gate(manifest, "preflight", episode_path=episode)
    save_manifest(episode, manifest)

    image = _still(repo / "still.png")
    video = make_color_clip(repo / "clip.mp4", "blue")
    audio = make_tone(repo / "line.wav")
    import_manual_asset(project, episode, shot_id="shot-001", kind="image", source=image)
    import_manual_asset(project, episode, shot_id="shot-001", kind="video", source=video)
    result = import_manual_asset(project, episode, shot_id="shot-001", kind="audio", source=audio)
    assert result["missing"] == []
    assert load_manifest(episode)["state"] == "REVIEW_REQUIRED"
    stored = Path(result["path"])
    assert stored.is_file()

    retry = import_manual_asset(
        project,
        episode,
        shot_id="shot-001",
        kind="video",
        source=make_color_clip(repo / "clip-b.mp4", "green"),
        new_attempt=True,
    )
    assert retry["version"] != "v001" or Path(retry["path"]).name != "v001.mp4"
    assert stored.is_file()


def test_invalid_manual_import_does_not_crash(repo: Path) -> None:
    project, episode = _manual_ready(repo)
    manifest = load_manifest(episode)
    approve_gate(manifest, "script", episode_path=episode)
    save_manifest(episode, manifest)
    plan_manual_production(project, episode)
    manifest = load_manifest(episode)
    approve_gate(manifest, "preflight", episode_path=episode)
    save_manifest(episode, manifest)
    bad = repo / "notes.txt"
    bad.write_text("not media", encoding="utf-8")
    with pytest.raises(ValidationError):
        import_manual_asset(project, episode, shot_id="shot-001", kind="video", source=bad)
    assert missing_manual_assets(episode)


def test_manual_mode_blocks_cli_generate(repo: Path) -> None:
    project, episode = _manual_ready(repo)
    code = main(["episode", "generate", "--project", "demo", "--episode", "ep01"])
    assert code != 0
    assert load_manifest(episode)["jobs"] == []


def test_episode_completion_still_needs_final_approval(repo: Path) -> None:
    project, episode = _manual_ready(repo)
    manifest = load_manifest(episode)
    approve_gate(manifest, "script", episode_path=episode)
    save_manifest(episode, manifest)
    plan_manual_production(project, episode)
    manifest = load_manifest(episode)
    approve_gate(manifest, "preflight", episode_path=episode)
    save_manifest(episode, manifest)
    import_manual_asset(project, episode, shot_id="shot-001", kind="image", source=_still(repo / "still.png"))
    import_manual_asset(
        project,
        episode,
        shot_id="shot-001",
        kind="video",
        source=make_color_clip(repo / "clip.mp4", "red"),
    )
    import_manual_asset(
        project,
        episode,
        shot_id="shot-001",
        kind="audio",
        source=make_tone(repo / "line.wav"),
    )
    assembled = execute_next(project, episode)
    assert assembled["id"] == "assemble"
    assert assembled["executed"] is True
    follow = next_action(project, episode)
    assert follow["id"] == "approve_assets"
    manifest = load_manifest(episode)
    assert manifest["state"] == "FINAL_REVIEW"
    assert manifest["approvals"]["final"]["approved"] is False
    with pytest.raises(ApprovalError):
        from engine.approvals.gates import require_gate

        require_gate(manifest, "final")
