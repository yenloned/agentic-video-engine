from __future__ import annotations

from pathlib import Path

from engine.episodes import create_episode
from engine.io_utils import read_yaml, write_json, write_text, write_yaml
from engine.projects import create_project

CUSTOM_SCRIPT = """# Episode script

NARRATOR: A night shift starts with one locked door.
NARRATOR: The courier waits. The light stays off.
"""

CUSTOM_STORYBOARD = {
    "episode_id": "ep01",
    "aspect_ratio": "9:16",
    "shots": [
        {
            "id": "shot-001",
            "order": 1,
            "duration_seconds": 4,
            "image_prompt": "An original night courier waits beside a locked office door.",
            "video_prompt": "Slow push-in as the courier checks the handle.",
            "narration": "A night shift starts with one locked door.",
            "trim_start": 0,
            "trim_end": None,
        }
    ],
    "captions": [
        {
            "start": 0.0,
            "end": 3.5,
            "text": "A night shift starts with one locked door.",
        }
    ],
}


def make_ready_project(repo: Path, name: str = "demo") -> tuple[Path, Path]:
    project = create_project(name, repo)
    config = read_yaml(project / "project.yaml")
    config["language"] = "en"
    config["character_references_required"] = False
    config["generation"] = {
        "image_model": "fake_image",
        "video_model": "fake_video",
        "audio_model": "fake_audio",
    }
    write_yaml(project / "project.yaml", config)
    write_yaml(
        project / "characters.yaml",
        {
            "characters": [
                {
                    "id": "night-courier",
                    "name": "Night Courier",
                    "role": "protagonist",
                    "description": "An original night courier with a navy coat and a brass keyring.",
                    "reference_images": [],
                }
            ]
        },
    )
    write_text(
        project / "art-style.md",
        "# Art style\n\nClean original 2D illustration with navy night lighting.\n",
    )
    write_text(
        project / "storytelling.md",
        "# Storytelling\n\nKeep each episode to one locked-door problem and a quiet ending.\n",
    )
    write_yaml(
        project / "narrator.yaml",
        {
            "language": "en",
            "style": "quiet suspense",
            "pace": "slow",
            "notes": "One narrator. Captions need timestamps.",
            "voice_id": "voice-demo",
            "voice_type": "preset",
        },
    )
    episode = create_episode(name, "ep01", root=repo)
    write_text(episode / "script.md", CUSTOM_SCRIPT)
    storyboard = dict(CUSTOM_STORYBOARD)
    write_json(episode / "storyboard.json", storyboard)
    return project, episode
