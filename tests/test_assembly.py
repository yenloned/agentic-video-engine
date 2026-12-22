from __future__ import annotations

from pathlib import Path

from engine.episodes import create_episode
from engine.io_utils import write_json
from engine.pipeline.assemble import assemble_episode
from engine.pipeline.validate import validate_output
from engine.projects import create_project
from engine.state.manifest_store import load_manifest, save_manifest
from tests.conftest import make_color_clip, make_tone


def test_ffmpeg_assembly_and_validation(repo: Path) -> None:
    project = create_project("demo", repo)
    config_path = project / "project.yaml"
    text = config_path.read_text(encoding="utf-8")
    text = text.replace("width: 1080", "width: 320").replace("height: 1920", "height: 568")
    config_path.write_text(text, encoding="utf-8")
    episode = create_episode("demo", "ep01", root=repo)
    write_json(
        episode / "storyboard.json",
        {
            "episode_id": "ep01",
            "aspect_ratio": "9:16",
            "shots": [
                {
                    "id": "shot-001",
                    "order": 1,
                    "duration_seconds": 1,
                    "video_prompt": "clip one",
                    "trim_start": 0,
                },
                {
                    "id": "shot-002",
                    "order": 2,
                    "duration_seconds": 1,
                    "video_prompt": "clip two",
                    "trim_start": 0,
                },
            ],
            "captions": [
                {"start": 0.0, "end": 0.9, "text": "First caption"},
                {"start": 1.0, "end": 1.9, "text": "Second caption"},
            ],
        },
    )
    v1 = make_color_clip(episode / "assets" / "videos" / "shot-001" / "v001.mp4", "red")
    v2 = make_color_clip(episode / "assets" / "videos" / "shot-002" / "v001.mp4", "blue")
    a1 = make_tone(episode / "assets" / "audio" / "shot-001" / "v001.wav", freq=440)
    a2 = make_tone(episode / "assets" / "audio" / "shot-002" / "v001.wav", freq=660)
    manifest = load_manifest(episode)
    manifest["state"] = "REVIEW_REQUIRED"
    manifest["assets"]["shots"] = {
        "shot-001": {
            "selected_version": "v001",
            "approved_version": None,
            "versions": {"v001": {"approved": False, "paths": {"video": str(v1), "audio": str(a1)}}},
        },
        "shot-002": {
            "selected_version": "v001",
            "approved_version": None,
            "versions": {"v001": {"approved": False, "paths": {"video": str(v2), "audio": str(a2)}}},
        },
    }
    save_manifest(episode, manifest)
    output = assemble_episode(project, episode, root=repo)
    assert output.is_file()
    report = validate_output(output, expected_width=320, expected_height=568, expected_fps=30)
    assert report["duration"] >= 1.8
    reloaded = load_manifest(episode)
    assert reloaded["state"] == "FINAL_REVIEW"
    assert reloaded["assembly"]["validated"] is True
