"""Stop production until private creative customization is complete."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.episodes import DEFAULT_SCRIPT, DEFAULT_STORYBOARD, load_storyboard
from engine.errors import CustomizationError
from engine.io_utils import read_json, read_text, read_yaml
from engine.paths import templates_dir
from engine.pipeline.authoring import external_needs_new_story, is_external_authoring
from engine.schemas.project import validate_project_files

PLACEHOLDER_SCRIPT_MARKERS = (
    "Replace this placeholder with the approved script.",
    "Replace this file with your own private script",
)


def check_project_customization(project_path: Path, root: Path | None = None) -> dict[str, Any]:
    loaded = validate_project_files(project_path)
    missing: list[dict[str, str]] = []
    templates = templates_dir(root)

    _require_custom_text(
        missing,
        factor="art_style",
        current=str(loaded["art-style.md"]),
        template_path=templates / "art-style.example.md",
        ask="Customize art-style.md with this series' visual identity.",
    )
    _require_custom_text(
        missing,
        factor="storytelling",
        current=str(loaded["storytelling.md"]),
        template_path=templates / "storytelling.example.md",
        ask="Customize storytelling.md with this series' story rules.",
    )
    _check_language(missing, loaded["project.yaml"], loaded["narrator.yaml"])
    _check_story_pov(missing, loaded["project.yaml"], loaded["characters.yaml"])
    _check_characters(missing, project_path, loaded["project.yaml"], loaded["characters.yaml"], templates)
    _check_narrator(missing, loaded["narrator.yaml"], templates / "narrator.example.yaml")
    _check_generation_preferences(
        missing,
        loaded["project.yaml"],
        require_models=False,
    )
    from engine.pipeline.reel_reference import missing_reel_reference_items

    missing.extend(missing_reel_reference_items(project_path, root=root))

    return _result(project_path.name, None, missing)


def check_episode_readiness(
    project_path: Path,
    episode_path: Path,
    *,
    require_models: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    project_report = check_project_customization(project_path, root=root)
    missing = list(project_report["missing"])
    loaded = validate_project_files(project_path)

    script_path = episode_path / "script.md"
    if not script_path.is_file():
        missing.append(_item("script", "Episode script is missing.", "Write episodes/<id>/script.md."))
    else:
        script = read_text(script_path)
        if _is_placeholder_script(script):
            missing.append(
                _item(
                    "script",
                    "Episode script is still a placeholder.",
                    "Replace the placeholder script with the real episode script.",
                )
            )

    storyboard_path = episode_path / "storyboard.json"
    if not storyboard_path.is_file():
        missing.append(
            _item("storyboard", "Episode storyboard is missing.", "Write episodes/<id>/storyboard.json.")
        )
    else:
        storyboard = load_storyboard(episode_path)
        if _is_placeholder_storyboard(storyboard):
            missing.append(
                _item(
                    "storyboard",
                    "Episode storyboard is still the default placeholder.",
                    "Replace the placeholder storyboard with shots for this episode.",
                )
            )
        if not storyboard.get("captions"):
            missing.append(
                _item(
                    "captions",
                    "Storyboard has no timestamped captions.",
                    "Add captions with explicit start and end times.",
                )
            )

    generation = loaded["project.yaml"].get("generation") or {}
    manual = str(generation.get("mode") or "cli").strip() == "manual"
    _check_generation_preferences(
        missing,
        loaded["project.yaml"],
        require_models=require_models and not manual,
    )
    if require_models and not manual:
        _check_models_for_storyboard(missing, loaded["project.yaml"], episode_path)
        _check_voice_for_narration(missing, loaded["narrator.yaml"], episode_path)

    report = _result(project_path.name, episode_path.name, missing)
    needs_new_story = external_needs_new_story(project_path, episode_path)
    report["writing_handoff_required"] = episode_needs_writing(episode_path) or needs_new_story
    if needs_new_story and not episode_needs_writing(episode_path):
        missing.append(
            _item(
                "claude_draft",
                "Current episode draft is not a Claude NEW_EPISODE import.",
                "Export a standalone Claude prompt with `--mode NEW_EPISODE`. "
                "Do not revise a local or Cursor-seeded draft.",
            )
        )
        report = _result(project_path.name, episode_path.name, missing)
        report["writing_handoff_required"] = True
    if report["writing_handoff_required"]:
        if is_external_authoring(project_path):
            report["next_action"] = (
                "Export a standalone Claude prompt with "
                "`agentic-video episode export-prompt --mode NEW_EPISODE`. "
                "Do not choose a topic, write the story, or hand Claude a Cursor draft."
            )
        else:
            report["next_action"] = (
                "Write the draft, or give the user one complete standalone Claude prompt "
                "with the standard DRAFT format. Do not stop with only questions."
            )
    return report


def episode_needs_writing(episode_path: Path) -> bool:
    script_path = episode_path / "script.md"
    storyboard_path = episode_path / "storyboard.json"
    if not script_path.is_file() or not storyboard_path.is_file():
        return True
    if _is_placeholder_script(read_text(script_path)):
        return True
    try:
        storyboard = load_storyboard(episode_path)
    except Exception:
        return True
    return _is_placeholder_storyboard(storyboard)


def assert_project_customization(project_path: Path, root: Path | None = None) -> dict[str, Any]:
    report = check_project_customization(project_path, root=root)
    _raise_if_missing(report)
    return report


def assert_episode_ready(
    project_path: Path,
    episode_path: Path,
    *,
    require_models: bool = True,
    root: Path | None = None,
) -> dict[str, Any]:
    report = check_episode_readiness(
        project_path,
        episode_path,
        require_models=require_models,
        root=root,
    )
    _raise_if_missing(report)
    return report


def _raise_if_missing(report: dict[str, Any]) -> None:
    if report["ready"]:
        return
    lines = [
        "Customization is incomplete. Stop and ask the user for the missing factors.",
        "Do not plan, generate, or regenerate until these are provided:",
    ]
    for item in report["missing"]:
        lines.append(f"- {item['factor']}: {item['ask']}")
    raise CustomizationError("\n".join(lines))


def _result(project_id: str, episode_id: str | None, missing: list[dict[str, str]]) -> dict[str, Any]:
    # Deduplicate by factor+ask while preserving order.
    unique: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in missing:
        key = (item["factor"], item["ask"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return {
        "project_id": project_id,
        "episode_id": episode_id,
        "ready": not unique,
        "missing": unique,
        "next_action": (
            "Customization is complete."
            if not unique
            else "Stop. Ask the user for the missing customization factors, then run the check again."
        ),
    }


def _item(factor: str, detail: str, ask: str) -> dict[str, str]:
    return {"factor": factor, "detail": detail, "ask": ask}


def _normalize(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def _require_custom_text(
    missing: list[dict[str, str]],
    *,
    factor: str,
    current: str,
    template_path: Path,
    ask: str,
) -> None:
    if not current.strip():
        missing.append(_item(factor, f"{factor} is empty.", ask))
        return
    if template_path.is_file() and _normalize(current) == _normalize(template_path.read_text(encoding="utf-8")):
        missing.append(_item(factor, f"{factor} is still the public template.", ask))


def _check_story_pov(
    missing: list[dict[str, str]],
    project: dict[str, Any],
    characters_doc: dict[str, Any],
) -> None:
    raw = project.get("story_pov")
    if not isinstance(raw, dict):
        return
    mode = str(raw.get("mode") or "").strip()
    owner = str(raw.get("owner") or "").strip()
    if mode != "fixed":
        return
    character_ids = {
        str(character.get("id") or "").strip()
        for character in (characters_doc.get("characters") or [])
        if isinstance(character, dict)
    }
    if not owner or owner not in character_ids:
        missing.append(
            _item(
                "story_pov",
                "story_pov.mode is fixed but owner is missing or not a character id.",
                "Set story_pov.owner to an existing character id in characters.yaml.",
            )
        )


def _check_language(missing: list[dict[str, str]], project: dict[str, Any], narrator: dict[str, Any]) -> None:
    project_language = str(project.get("language") or "").strip()
    narrator_language = str(narrator.get("language") or "").strip()
    if not project_language:
        missing.append(_item("language", "project.yaml language is missing.", "Set project.yaml language."))
    if not narrator_language:
        missing.append(_item("language", "narrator.yaml language is missing.", "Set narrator.yaml language."))
    if project_language and narrator_language and project_language != narrator_language:
        missing.append(
            _item(
                "language",
                "project.yaml and narrator.yaml languages do not match.",
                "Make project.yaml language and narrator.yaml language the same.",
            )
        )


def _check_characters(
    missing: list[dict[str, str]],
    project_path: Path,
    project: dict[str, Any],
    characters_doc: dict[str, Any],
    templates: Path,
) -> None:
    template_path = templates / "characters.example.yaml"
    if template_path.is_file():
        template = read_yaml(template_path)
        if characters_doc == template:
            missing.append(
                _item(
                    "characters",
                    "characters.yaml is still the public template.",
                    "Replace the placeholder characters with this series' characters.",
                )
            )
    characters = characters_doc.get("characters") or []
    require_refs = bool(project.get("character_references_required"))
    if require_refs:
        from engine.pipeline.character_sheets import missing_sheet_items

        missing.extend(missing_sheet_items(project_path))
    for character in characters:
        char_id = str(character.get("id") or "")
        description = str(character.get("description") or "").strip()
        if not description:
            missing.append(
                _item(
                    "characters",
                    f"Character '{char_id}' has no description.",
                    f"Add a description for character '{char_id}'.",
                )
            )
        refs = character.get("reference_images") or []
        for ref in refs:
            ref_path = Path(str(ref))
            if not ref_path.is_absolute():
                ref_path = project_path / ref_path
            if not ref_path.is_file():
                missing.append(
                    _item(
                        "character_references",
                        f"Missing reference file for '{char_id}': {ref}",
                        f"Put the missing reference image in place: {ref}",
                    )
                )


def _check_narrator(
    missing: list[dict[str, str]],
    narrator: dict[str, Any],
    template_path: Path,
) -> None:
    if template_path.is_file():
        template = read_yaml(template_path)
        comparable = {key: narrator.get(key) for key in ("language", "style", "pace", "notes")}
        template_comparable = {key: template.get(key) for key in ("language", "style", "pace", "notes")}
        if comparable == template_comparable:
            missing.append(
                _item(
                    "narrator",
                    "narrator.yaml is still the public template.",
                    "Customize narrator.yaml: language, style, pace, and notes.",
                )
            )
    if not str(narrator.get("style") or "").strip():
        missing.append(_item("narrator", "Narrator style is missing.", "Set narrator.yaml style."))


def _check_generation_preferences(
    missing: list[dict[str, str]],
    project: dict[str, Any],
    *,
    require_models: bool,
) -> None:
    generation = project.get("generation")
    if not isinstance(generation, dict):
        missing.append(
            _item("generation", "generation settings are missing.", "Add generation settings to project.yaml.")
        )
        return
    if not require_models:
        return
    if not str(generation.get("video_model") or "").strip():
        missing.append(
            _item(
                "generation",
                "video_model is not set.",
                "Discover models and set generation.video_model in project.yaml.",
            )
        )


def _check_models_for_storyboard(
    missing: list[dict[str, str]],
    project: dict[str, Any],
    episode_path: Path,
) -> None:
    storyboard_path = episode_path / "storyboard.json"
    if not storyboard_path.is_file():
        return
    storyboard = read_json(storyboard_path)
    generation = project.get("generation") or {}
    shots = storyboard.get("shots") or []
    needs_image = any(str(shot.get("image_prompt") or "").strip() for shot in shots)
    needs_audio = any(str(shot.get("narration") or "").strip() for shot in shots)
    if needs_image and not str(generation.get("image_model") or "").strip():
        missing.append(
            _item(
                "generation",
                "image_model is not set.",
                "Discover models and set generation.image_model in project.yaml.",
            )
        )
    if needs_audio and not str(generation.get("audio_model") or "").strip():
        missing.append(
            _item(
                "generation",
                "audio_model is not set.",
                "Discover models and set generation.audio_model in project.yaml.",
            )
        )


def _check_voice_for_narration(
    missing: list[dict[str, str]],
    narrator: dict[str, Any],
    episode_path: Path,
) -> None:
    storyboard_path = episode_path / "storyboard.json"
    if not storyboard_path.is_file():
        return
    storyboard = read_json(storyboard_path)
    needs_audio = any(str(shot.get("narration") or "").strip() for shot in storyboard.get("shots") or [])
    if needs_audio and not str(narrator.get("voice_id") or "").strip():
        missing.append(
            _item(
                "narrator_voice",
                "narrator.yaml voice_id is empty.",
                "Choose a narrator voice and set narrator.yaml voice_id.",
            )
        )


def _is_placeholder_script(script: str) -> bool:
    text = script.strip()
    if not text:
        return True
    if _normalize(text) == _normalize(DEFAULT_SCRIPT):
        return True
    return any(marker in text for marker in PLACEHOLDER_SCRIPT_MARKERS)


def _is_placeholder_storyboard(storyboard: dict[str, Any]) -> bool:
    default_prompt = DEFAULT_STORYBOARD["shots"][0]["image_prompt"]
    shots = storyboard.get("shots") or []
    return any(str(shot.get("image_prompt") or "") == default_prompt for shot in shots)
