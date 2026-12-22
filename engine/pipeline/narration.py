"""Single-narrator TTS payload helpers."""

from __future__ import annotations

import re
from typing import Any

from engine.errors import ValidationError

SPEAKER_LABEL = re.compile(
    r"^\s*(?:旁白|narrator|lok|ching|樂仔|晴晴|announcer|announcement|廣播|[A-Za-z][A-Za-z0-9_-]{0,20})\s*[:：]\s*",
    re.IGNORECASE,
)
STAGE_DIRECTION = re.compile(r"^\s*(\[.*\]|\(.*\)|（.*）)\s*$")


def requires_single_narrator(project: dict[str, Any], narrator: dict[str, Any]) -> bool:
    generation = project.get("generation") or {}
    if str(generation.get("narration_mode") or "") == "single_narrator":
        return True
    if narrator.get("reads_all_dialogue") is True:
        return True
    if narrator.get("voice_count") == 1:
        return True
    if narrator.get("separate_character_voices") is False:
        return True
    return False


def assert_single_narrator(
    project: dict[str, Any],
    narrator: dict[str, Any],
    storyboard: dict[str, Any],
) -> None:
    if not requires_single_narrator(project, narrator):
        return
    if narrator.get("separate_character_voices") is True:
        raise ValidationError("This project uses one narrator. Separate character voices are not allowed.")
    if isinstance(narrator.get("voice_count"), int) and narrator["voice_count"] != 1:
        raise ValidationError("This project uses one narrator. voice_count must be 1.")
    extra_voices = narrator.get("character_voices") or storyboard.get("character_voices")
    if extra_voices:
        raise ValidationError("This project uses one narrator. A second voice assignment is not allowed.")
    narrator_voice = str(narrator.get("voice_id") or "").strip()
    for shot in storyboard.get("shots") or []:
        shot_voice = str(shot.get("voice_id") or shot.get("speaker_voice") or "").strip()
        if shot_voice and narrator_voice and shot_voice != narrator_voice:
            raise ValidationError(
                f"Shot {shot.get('id')} assigns a second voice. Use the project narrator only."
            )
        if shot_voice and not narrator_voice:
            raise ValidationError(
                f"Shot {shot.get('id')} assigns a voice_id. Use narrator.yaml voice_id only."
            )


def tts_text(raw: str | None) -> str:
    lines: list[str] = []
    for line in str(raw or "").splitlines():
        stripped = line.strip()
        if not stripped or STAGE_DIRECTION.match(stripped):
            continue
        cleaned = SPEAKER_LABEL.sub("", stripped).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)


def tts_payload(shot: dict[str, Any], narrator: dict[str, Any]) -> dict[str, Any] | None:
    prompt = tts_text(shot.get("spoken_text") or shot.get("narration"))
    if not prompt:
        return None
    payload = {"prompt": prompt}
    voice_id = str(narrator.get("voice_id") or "").strip()
    if voice_id:
        payload["voice_id"] = voice_id
    return payload
