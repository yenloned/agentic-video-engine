from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from engine.approvals.gates import approve_gate
from engine.assets.versioning import next_version
from engine.episodes import create_episode
from engine.errors import ApprovalError, RecoveryError
from engine.pipeline.generate import generate_episode, plan_episode
from engine.pipeline.regenerate import prepare_regeneration
from engine.projects import create_project
from engine.state.manifest_store import load_manifest, save_manifest
from engine.state.recovery import assert_safe_to_submit
from tests.fakes import FakeProvider


def _ready_project(repo: Path) -> tuple[Path, Path]:
    project = create_project("demo", repo)
    config_path = project / "project.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config["generation"] = {
        "image_model": "fake_image",
        "video_model": "fake_video",
        "audio_model": "fake_audio",
    }
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    episode = create_episode("demo", "ep01", root=repo)
    return project, episode


def test_generation_requires_approvals(repo: Path) -> None:
    project, episode = _ready_project(repo)
    provider = FakeProvider()
    with pytest.raises(ApprovalError):
        plan_episode(project, episode, provider)


def test_plan_generate_version_and_targeted_regen(repo: Path) -> None:
    project, episode = _ready_project(repo)
    provider = FakeProvider()
    manifest = load_manifest(episode)
    approve_gate(manifest, "script")
    save_manifest(episode, manifest)

    plan = plan_episode(project, episode, provider)
    assert plan["estimate_reliable"] is True
    manifest = load_manifest(episode)
    approve_gate(manifest, "preflight")
    save_manifest(episode, manifest)

    dry = generate_episode(project, episode, provider, execute=False)
    assert dry["dry_run"] is True
    assert provider.submit_count == 0

    generate_episode(project, episode, provider, execute=True, confirm_spend=True)
    manifest = load_manifest(episode)
    assert manifest["state"] == "REVIEW_REQUIRED"
    shot = manifest["assets"]["shots"]["shot-001"]
    assert shot["selected_version"] == "v001"
    first_video = Path(shot["versions"]["v001"]["paths"]["video"])
    assert first_video.is_file()

    approve_gate(manifest, "assets")
    from engine.assets.versioning import mark_selected_approved

    mark_selected_approved(manifest)
    save_manifest(episode, manifest)

    regen = prepare_regeneration(project, episode, "shot-001", provider)
    assert regen["preserved_approved_versions"] == ["v001"]
    manifest = load_manifest(episode)
    approve_gate(manifest, "preflight")
    save_manifest(episode, manifest)
    generate_episode(project, episode, provider, execute=True, confirm_spend=True)
    manifest = load_manifest(episode)
    shot = manifest["assets"]["shots"]["shot-001"]
    assert shot["selected_version"] == "v002"
    assert shot["versions"]["v001"]["approved"] is True
    assert Path(shot["versions"]["v001"]["paths"]["video"]).is_file()
    assert Path(shot["versions"]["v002"]["paths"]["video"]).is_file()
    assert next_version(shot["versions"]) == "v003"


def test_recovery_blocks_duplicate_submit() -> None:
    manifest = {
        "jobs": [
            {
                "shot_id": "shot-001",
                "kind": "video",
                "job_id": None,
                "status": "submitting",
            }
        ],
        "retry_counts": {},
    }
    with pytest.raises(RecoveryError):
        assert_safe_to_submit(manifest, "shot-001", "video")
