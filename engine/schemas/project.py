"""Creative project configuration validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ValidationError
from engine.io_utils import read_text, read_yaml
from engine.privacy import scan_text_for_secrets

REQUIRED_PROJECT_FILES = (
    "project.yaml",
    "characters.yaml",
    "art-style.md",
    "storytelling.md",
    "narrator.yaml",
)

FORBIDDEN_SECRET_KEYS = {
    "password",
    "api_key",
    "apikey",
    "token",
    "access_token",
    "secret",
    "github_token",
    "higgsfield_token",
}


def load_project_config(project_path: Path) -> dict[str, Any]:
    validate_project_files(project_path)
    config = read_yaml(project_path / "project.yaml")
    if not isinstance(config, dict):
        raise ValidationError("project.yaml must contain a mapping.")
    return config


def validate_project_files(project_path: Path) -> dict[str, Any]:
    if not project_path.is_dir():
        raise ValidationError(f"Project directory not found: {project_path}")

    loaded: dict[str, Any] = {}
    for filename in REQUIRED_PROJECT_FILES:
        path = project_path / filename
        if not path.is_file():
            raise ValidationError(f"Missing project file: {filename}")
        text = read_text(path)
        _reject_secrets(filename, text)
        if filename.endswith(".yaml"):
            data = read_yaml(path)
            if not isinstance(data, dict):
                raise ValidationError(f"{filename} must contain a mapping.")
            _reject_secret_keys(filename, data)
            loaded[filename] = data
        else:
            if not text.strip():
                raise ValidationError(f"{filename} must not be empty.")
            loaded[filename] = text

    _validate_project_yaml(loaded["project.yaml"])
    _validate_characters(loaded["characters.yaml"])
    _validate_narrator(loaded["narrator.yaml"])
    _validate_story_pov(loaded["project.yaml"], loaded["characters.yaml"])
    _validate_authoring(loaded["project.yaml"])
    _validate_reel_reference(loaded["project.yaml"])
    return loaded


def _validate_project_yaml(data: dict[str, Any]) -> None:
    for key in ("name", "language", "aspect_ratio", "credits", "generation", "output"):
        if key not in data:
            raise ValidationError(f"project.yaml is missing '{key}'.")
    if data["aspect_ratio"] not in {"9:16", "16:9", "1:1"}:
        raise ValidationError("aspect_ratio must be 9:16, 16:9, or 1:1.")
    credits = data["credits"]
    if not isinstance(credits, dict):
        raise ValidationError("credits must be a mapping.")
    budget = credits.get("per_episode_budget")
    retries = credits.get("max_retries")
    if not isinstance(budget, (int, float)) or budget <= 0:
        raise ValidationError("credits.per_episode_budget must be a positive number.")
    if not isinstance(retries, int) or retries < 0:
        raise ValidationError("credits.max_retries must be an integer >= 0.")
    generation = data["generation"]
    if not isinstance(generation, dict):
        raise ValidationError("generation must be a mapping.")
    mode = str(generation.get("mode") or "cli").strip() or "cli"
    if mode not in {"cli", "manual"}:
        raise ValidationError("generation.mode must be cli or manual.")
    output = data["output"]
    if not isinstance(output, dict):
        raise ValidationError("output must be a mapping.")
    for key in ("width", "height", "fps"):
        if not isinstance(output.get(key), int) or output[key] <= 0:
            raise ValidationError(f"output.{key} must be a positive integer.")


def _validate_reel_reference(project: dict[str, Any]) -> None:
    raw = project.get("reel_reference")
    if raw is None:
        return
    if not isinstance(raw, dict):
        raise ValidationError("reel_reference must be a mapping.")
    source = str(raw.get("source") or "muse").strip() or "muse"
    if source != "muse":
        raise ValidationError("reel_reference.source must be muse.")
    pages = raw.get("pages")
    if pages is None:
        return
    if not isinstance(pages, list):
        raise ValidationError("reel_reference.pages must be a list.")
    for index, page in enumerate(pages):
        if isinstance(page, str):
            if not page.strip():
                raise ValidationError(f"reel_reference.pages[{index}] is empty.")
            continue
        if not isinstance(page, dict):
            raise ValidationError(f"reel_reference.pages[{index}] must be a handle or mapping.")
        handle = str(page.get("handle") or "").strip()
        url = str(page.get("url") or "").strip()
        if not handle and not url:
            raise ValidationError(f"reel_reference.pages[{index}] needs a handle or url.")


def _validate_authoring(project: dict[str, Any]) -> None:
    raw = project.get("authoring")
    if raw is None:
        return
    if not isinstance(raw, dict):
        raise ValidationError("authoring must be a mapping.")
    mode = str(raw.get("mode") or "").strip()
    if mode not in {"internal", "external"}:
        raise ValidationError("authoring.mode must be internal or external.")
    writer = str(raw.get("writer") or "").strip()
    if mode == "external" and writer != "claude":
        raise ValidationError("authoring.writer must be claude when authoring.mode is external.")


def _validate_story_pov(project: dict[str, Any], characters_doc: dict[str, Any]) -> None:
    raw = project.get("story_pov")
    if raw is None:
        return
    if not isinstance(raw, dict):
        raise ValidationError("story_pov must be a mapping.")
    mode = str(raw.get("mode") or "").strip()
    if mode not in {"fixed", "selectable"}:
        raise ValidationError("story_pov.mode must be fixed or selectable.")
    owner = str(raw.get("owner") or "").strip()
    character_ids = {
        str(character.get("id") or "").strip()
        for character in (characters_doc.get("characters") or [])
        if isinstance(character, dict)
    }
    if mode == "fixed":
        if not owner:
            raise ValidationError("story_pov.owner is required when story_pov.mode is fixed.")
        if owner not in character_ids:
            raise ValidationError(f"story_pov.owner '{owner}' is not a character id in characters.yaml.")
    elif owner and owner not in character_ids:
        raise ValidationError(f"story_pov.owner '{owner}' is not a character id in characters.yaml.")


def _validate_characters(data: dict[str, Any]) -> None:
    characters = data.get("characters")
    if not isinstance(characters, list) or not characters:
        raise ValidationError("characters.yaml must include a non-empty characters list.")
    seen: set[str] = set()
    for index, character in enumerate(characters):
        if not isinstance(character, dict):
            raise ValidationError(f"Character #{index + 1} must be a mapping.")
        char_id = character.get("id")
        name = character.get("name")
        if not char_id or not name:
            raise ValidationError("Each character needs an id and a name.")
        if char_id in seen:
            raise ValidationError(f"Duplicate character id: {char_id}")
        seen.add(str(char_id))


def _validate_narrator(data: dict[str, Any]) -> None:
    if not data.get("language"):
        raise ValidationError("narrator.yaml must include language.")
    if not data.get("style"):
        raise ValidationError("narrator.yaml must include style.")


def _reject_secrets(filename: str, text: str) -> None:
    hits = scan_text_for_secrets(text)
    if hits:
        raise ValidationError(
            f"{filename} looks like it contains secret material ({', '.join(hits)}). "
            "Keep credentials out of project files."
        )


def _reject_secret_keys(filename: str, data: Any, prefix: str = "") -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            lowered = str(key).lower()
            path = f"{prefix}.{key}" if prefix else str(key)
            if lowered in FORBIDDEN_SECRET_KEYS:
                raise ValidationError(
                    f"{filename} contains forbidden credential field '{path}'."
                )
            _reject_secret_keys(filename, value, path)
    elif isinstance(data, list):
        for index, item in enumerate(data):
            _reject_secret_keys(filename, item, f"{prefix}[{index}]")
