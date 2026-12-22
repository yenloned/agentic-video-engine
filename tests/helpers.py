from __future__ import annotations

from pathlib import Path

from engine.episodes import create_episode
from engine.io_utils import read_yaml, write_json, write_text, write_yaml
from engine.pipeline.story_qa import run_story_qa
from engine.projects import create_project

PASSING_REVIEW = {
    "episode_id": "ep01",
    "timing_status": "estimated",
    "human_approved": False,
    "checks": {
        "escalation": {
            "verdict": "PASS",
            "evidence": "The courier tries the handle after finding the door locked.",
        },
        "causality": {
            "verdict": "PASS",
            "evidence": "If the locked door is removed, the courier has nothing to wait for.",
        },
        "payoff": {
            "verdict": "NEEDS HUMAN REVIEW",
            "evidence": "The light staying off is the ending beat. Humour or tone still needs a human.",
        },
        "performance": {
            "verdict": "PASS",
            "evidence": "The locked handle is visible. The narrator does not explain the lock.",
        },
        "delivery": {
            "verdict": "NEEDS HUMAN REVIEW",
            "evidence": "Timing is estimated until a narration track exists.",
        },
    },
}

CUSTOM_SCRIPT = """# Episode script

NARRATOR: A night shift starts with one locked door.
NARRATOR: The courier waits. The light stays off.
"""

PASSING_LOGIC = {
    "intentional_absurdity": False,
    "absurdity_rules": [],
    "objects": [
        {
            "id": "office-door",
            "kind": "door",
            "label": "office door",
            "owner": "",
            "location": "office-entrance",
            "state": "locked",
            "properties": {"state": "locked"},
            "audience_identity_established": True,
            "identity_facts": ["the office door is locked"],
        }
    ],
    "characters": [{"id": "night-courier", "location": "office-entrance", "knows": ["door-locked"]}],
    "locations": [{"id": "office-entrance"}],
    "events": [
        {
            "shot_id": "shot-001",
            "order": 1,
            "location": "office-entrance",
            "character_locations": {"night-courier": "office-entrance"},
            "character_moves": [],
            "object_states": {"office-door": {"location": "office-entrance", "state": "locked", "owner": ""}},
            "transitions": [],
            "actions": [
                {
                    "id": "check-handle",
                    "actor": "night-courier",
                    "effect": "courier-waits",
                    "uses_knowledge": ["door-locked"],
                    "requires_object": "office-door",
                }
            ],
            "knowledge_gained": [],
            "audience_sees": ["door-locked", "office-door", "courier-waits"],
            "audience_hears": ["door-locked"],
        }
    ],
    "causal_claims": [
        {
            "id": "wait-because-locked",
            "cause_action": "check-handle",
            "effect": "courier-waits",
            "demonstrated_in_shot": "shot-001",
        }
    ],
    "payoff": {"shot_id": "shot-001", "depends_on": ["door-locked"]},
}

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
    write_json(episode / "review.json", PASSING_REVIEW)
    write_json(episode / "story-logic.json", PASSING_LOGIC)
    report = run_story_qa(project, episode)
    if report.get("verdict") != "PASS":
        raise AssertionError(f"Ready project fixture failed story QA: {report.get('verdict')}")
    return project, episode
