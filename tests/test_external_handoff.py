from __future__ import annotations

import json
from pathlib import Path

import pytest

from engine.approvals.gates import approve_gate
from engine.cli import main
from engine.episodes import create_episode
from engine.errors import ApprovalError, ValidationError
from engine.io_utils import write_text, write_yaml
from engine.pipeline.authoring import assert_cursor_may_write, claude_new_episode_origin
from engine.pipeline.candidate_ledger import ledger_path, load_ledger, record_candidate, refresh_ledger
from engine.pipeline.external_handoff import (
    export_claude_prompt,
    export_correction_prompt,
    import_claude_response,
    record_unimported_candidate,
)
from engine.pipeline.generate import plan_episode
from engine.pipeline.story_qa import run_story_qa
from engine.projects import create_project
from engine.state.manifest_store import load_manifest
from tests.fakes import FakeProvider
from tests.fixtures.claude_story import valid_response
from tests.helpers import make_ready_project

REQUIRED_TEXT = {
    "creative-direction.md": "# Creative direction\n\nMira is the fixed story POV. Ken is the counterpart.\n",
    "character-bible.md": "# Character bible\n\nMira and Ken are unapproved draft characters.\n",
    "narrator-bible.md": "# Narrator bible\n\nOne narrator reads every line.\n",
    "scriptwriting-rules.md": "# Scriptwriting rules\n\nUse the project language. One narrator.\n",
    "quality-checklist.md": "# Quality checklist\n\nCheck escalation, causality, payoff, and POV.\n",
    "references.md": "# References\n\nBorrow everyday-comedy techniques. Do not copy plots or voices.\n",
    "production-guidelines.md": "# Production guidelines\n\nKeep shots simple. Timing stays estimated.\n",
}


def _external_project(repo: Path, name: str = "external-demo") -> tuple[Path, Path]:
    project = create_project(name, repo)
    config = {
        "name": name,
        "language": "en",
        "aspect_ratio": "9:16",
        "story_pov": {"mode": "fixed", "owner": "mira"},
        "authoring": {"mode": "external", "writer": "claude"},
        "credits": {"per_episode_budget": 200, "max_retries": 2},
        "generation": {"image_model": "fake_image", "video_model": "fake_video", "audio_model": "fake_audio"},
        "output": {"width": 1080, "height": 1920, "fps": 30, "video_codec": "libx264", "audio_codec": "aac"},
        "episode": {
            "target_seconds_min": 12,
            "target_seconds_max": 20,
            "preferred_seconds_min": 15,
            "preferred_seconds_max": 18,
        },
    }
    write_yaml(project / "project.yaml", config)
    write_yaml(
        project / "characters.yaml",
        {
            "approval_status": "pending",
            "characters": [
                {
                    "id": "mira",
                    "name": "Mira",
                    "role": "lead",
                    "description": "An original lead. Traits stay unapproved.",
                    "reference_images": [],
                },
                {
                    "id": "ken",
                    "name": "Ken",
                    "role": "counterpart",
                    "description": "An original counterpart. Traits stay unapproved.",
                    "reference_images": [],
                },
            ],
        },
    )
    write_yaml(
        project / "narrator.yaml",
        {
            "language": "en",
            "style": "deadpan",
            "pace": "natural",
            "notes": "One narrator. Captions need timestamps.",
            "voice_id": "",
            "voice_count": 1,
            "reads_all_dialogue": True,
        },
    )
    write_text(project / "art-style.md", "# Art style\n\nSimple original 2D office comedy.\n")
    write_text(project / "storytelling.md", "# Storytelling\n\nStart from a recognizable everyday friction.\n")
    for filename, text in REQUIRED_TEXT.items():
        write_text(project / filename, text)
    episode = create_episode(name, "ep01", root=repo)
    return project, episode


def test_external_project_blocks_cursor_writing(repo: Path) -> None:
    project, _episode = _external_project(repo)
    with pytest.raises(ValidationError, match="external authoring"):
        assert_cursor_may_write(project)
    assert (
        main(
            [
                "episode",
                "delegate",
                "--project",
                "external-demo",
                "--episode",
                "ep01",
                "--task",
                "write",
                "--model",
                "claude",
                "--decision",
                "A",
            ]
        )
        == 1
    )


def test_internal_project_still_allows_cursor_writing_guard(repo: Path) -> None:
    project, _episode = make_ready_project(repo)
    assert_cursor_may_write(project)


def test_export_contains_inline_context_without_placeholders(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    prompt = exported["prompt"]
    assert exported["model_calls"] == 0
    assert "NEW_EPISODE" in prompt
    assert "mira" in prompt
    assert "Mira is the fixed story POV" in prompt
    assert "Borrow everyday-comedy techniques" in prompt
    assert prompt.startswith("BLANK: [BLANK]")
    assert "If BLANK is filled, use, refer to, or follow up the story or topic in BLANK." in prompt
    assert "If BLANK is empty or still [BLANK], ignore BLANK." in prompt
    assert "Independently invent one original episode" in prompt
    assert "PROJECT_NAME_PLACEHOLDER" not in prompt
    assert "read the character bible" not in prompt.lower()
    assert "Locked door" not in prompt
    assert "The courier finds the door locked" not in prompt
    assert str(project.resolve()) not in prompt
    assert (episode / "handoff" / "new_episode-prompt.md").is_file()
    reused = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    assert reused["reused"] is True
    assert reused["request_id"] == exported["request_id"]
    filled = export_claude_prompt(
        project,
        episode,
        mode="NEW_EPISODE",
        blank="follow up the missed last train",
    )
    assert filled["reused"] is False
    assert filled["prompt"].startswith("BLANK: follow up the missed last train")
    assert "If BLANK is filled, use, refer to, or follow up the story or topic in BLANK." in filled["prompt"]


def test_missing_required_source_stops_export(repo: Path) -> None:
    project, episode = _external_project(repo)
    (project / "references.md").unlink()
    with pytest.raises(ValidationError, match="references.md"):
        export_claude_prompt(project, episode, mode="NEW_EPISODE")


def test_ledger_keeps_rejected_and_temporary_candidates_after_cache_clear(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    response = valid_response(request_id=exported["request_id"])
    record_unimported_candidate(project, json.dumps(response))
    record_candidate(
        project,
        {
            "candidate_id": "rejected-1",
            "episode_id": "ep01",
            "revision": "v001",
            "title": "Old rejected idea",
            "story_signature": response["story_signature"],
            "ending": "held look",
        },
        status="rejected",
    )
    cache = episode / "handoff"
    for path in cache.glob("*"):
        path.unlink()
    ledger = refresh_ledger(project)
    statuses = {item["status"] for item in ledger["candidates"]}
    assert "temporary" in statuses
    assert "rejected" in statuses
    assert ledger_path(project).is_file()
    fresh = export_claude_prompt(project, episode, mode="NEW_EPISODE", reuse_cache=False)
    assert "the only badge stays in a coat left inside" in fresh["prompt"]
    assert "Old rejected idea" in fresh["prompt"]


def test_revision_prompt_keeps_target_draft_and_findings(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    response = valid_response(request_id=exported["request_id"])
    import_claude_response(project, episode, json.dumps(response))
    revised = export_claude_prompt(
        project,
        episode,
        mode="REVISE_EPISODE",
        findings="Shot 2 does not show how Mira learns the badge is still inside.",
        reuse_cache=False,
    )
    prompt = revised["prompt"]
    assert "revision_target:" in prompt
    assert "Badge stays in the coat" in prompt
    assert "Shot 2 does not show how Mira learns the badge is still inside." in prompt
    assert "not a duplicate to avoid" in prompt
    assert "The only staff badge is in the coat." in prompt


def test_valid_json_imports_without_rewriting_dialogue(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    response = valid_response(request_id=exported["request_id"])
    result = import_claude_response(project, episode, json.dumps(response))
    script = (episode / "script.md").read_text(encoding="utf-8")
    assert result["approved"] is False
    assert result["dialogue_rewritten"] is False
    assert "Status: DRAFT. Not approved." in script
    assert "The only staff badge is in the coat." in script
    assert "Wait, where is the badge?" in script
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False
    ledger = load_ledger(project)
    assert any(item.get("status") == "unapproved_draft" for item in ledger["candidates"])


def test_malformed_stale_and_mismatched_responses_cannot_advance(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    original = (episode / "script.md").read_text(encoding="utf-8")
    with pytest.raises(ValidationError, match="JSON"):
        import_claude_response(project, episode, "not json")
    mismatched = valid_response(request_id="req-other")
    with pytest.raises(ValidationError, match="request_id"):
        import_claude_response(project, episode, json.dumps(mismatched))
    (project / "storytelling.md").write_text("# Storytelling\n\nChanged after export.\n", encoding="utf-8")
    valid = valid_response(request_id=exported["request_id"])
    with pytest.raises(ValidationError, match="Project settings changed"):
        import_claude_response(project, episode, json.dumps(valid))
    assert (episode / "script.md").read_text(encoding="utf-8") == original
    assert (episode / "handoff" / "last-raw-response.txt").is_file()


def test_history_change_invalidates_prompt_reuse(repo: Path) -> None:
    project, episode = _external_project(repo)
    first = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    record_candidate(
        project,
        {
            "candidate_id": "temp-2",
            "title": "Another candidate",
            "story_signature": {
                "situation": "missing umbrella",
                "premise": "both grab the same umbrella",
                "pov_goal_or_assumption": "Mira thinks it is hers",
                "conflict": "Ken already tagged it",
                "escalation_mechanism": "they pull at once",
                "payoff": "the tag is Ken's name",
            },
        },
        status="temporary",
    )
    second = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    assert second["reused"] is False
    assert second["request_id"] != first["request_id"]
    assert "both grab the same umbrella" in second["prompt"]


def test_review_or_approval_still_blocks_production(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    import_claude_response(project, episode, json.dumps(valid_response(request_id=exported["request_id"])))
    manifest = load_manifest(episode)
    assert claude_new_episode_origin(episode) is True
    with pytest.raises(ApprovalError):
        approve_gate(manifest, "script", episode_path=episode)
    with pytest.raises(ApprovalError):
        plan_episode(project, episode, FakeProvider())
    assert load_manifest(episode)["approvals"]["script"]["approved"] is False


def test_local_draft_cannot_be_revised_or_qa_checked(repo: Path) -> None:
    project, episode = _external_project(repo)
    write_text(
        episode / "script.md",
        "# Local draft\n\nNARRATOR: Cursor wrote this scene and these lines.\n",
    )
    write_text(episode / "storyboard.json", (episode / "storyboard.json").read_text(encoding="utf-8"))
    with pytest.raises(ValidationError, match="NEW_EPISODE"):
        export_claude_prompt(project, episode, mode="REVISE_EPISODE", findings="Fix shot 1.")
    with pytest.raises(ValidationError, match="NEW_EPISODE"):
        run_story_qa(project, episode)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    assert exported["mode"] == "NEW_EPISODE"
    assert "Independently invent one original episode" in exported["prompt"]
    assert "### Current script" not in exported["prompt"]
    assert "Cursor wrote this scene" not in exported["prompt"]
    assert "Do not continue, repair, or rewrite a previous local draft" in exported["prompt"]


def test_external_episode_create_rejects_attached_script(repo: Path, tmp_path: Path) -> None:
    project, _episode = _external_project(repo)
    script = tmp_path / "cursor-script.md"
    script.write_text("# Cursor script\n\nA plotted scene.\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="external authoring"):
        create_episode("external-demo", "ep02", script_path=script, root=repo)


def test_unimported_handoff_paste_does_not_change_ledger(repo: Path) -> None:
    project, episode = _external_project(repo)
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    paste = episode / "handoff" / "claude-response.json"
    paste.write_text(json.dumps(valid_response(request_id=exported["request_id"])), encoding="utf-8")
    ledger = refresh_ledger(project)
    assert all(item.get("candidate_id") != exported["request_id"] for item in ledger["candidates"])
    imported = import_claude_response(project, episode, paste.read_text(encoding="utf-8"))
    assert imported["revision"]
    ledger = refresh_ledger(project)
    assert any(item.get("status") == "unapproved_draft" for item in ledger["candidates"])


def test_failed_new_episode_import_keeps_new_episode_correction(repo: Path) -> None:
    project, episode = _external_project(repo)
    write_text(episode / "script.md", "# Local draft\n\nNARRATOR: An earlier local scene.\n")
    exported = export_claude_prompt(project, episode, mode="NEW_EPISODE")
    with pytest.raises(ValidationError, match="JSON"):
        import_claude_response(project, episode, "not json")
    correction = export_correction_prompt(project, episode, error="Claude response is not valid JSON.")
    assert correction["mode"] == "NEW_EPISODE"
    assert exported["request_id"] != correction["request_id"]
    assert "### Current script" not in correction["prompt"]
    assert "An earlier local scene" not in correction["prompt"]
