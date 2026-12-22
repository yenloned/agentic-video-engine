"""Parse a pasted writing draft into the existing episode files."""

from __future__ import annotations

import re
from typing import Any

from engine.errors import ValidationError
from engine.pipeline.narration import STAGE_DIRECTION
from engine.schemas.storyboard import validate_storyboard

HEADER_RE = re.compile(r"^([A-Za-z0-9_]+):\s*(.*)$")
SHOT_RE = re.compile(r"^SHOT\s+(\d+)\s*$", re.IGNORECASE)
SHOT_KEYS = {
    "id",
    "start_seconds",
    "end_seconds",
    "beat",
    "visible_action",
    "spoken_text",
    "silence",
    "image_prompt",
    "video_prompt",
}
SPEAKER_LABEL_RE = re.compile(
    r"^\s*(?:旁白|narrator|announcer|announcement|廣播|lok|ching|樂仔|晴晴)\s*[:：]",
    re.IGNORECASE,
)


def parse_draft_document(text: str) -> dict[str, Any]:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    first_content = next((line.strip() for line in lines if line.strip()), "")
    if first_content != "DRAFT":
        raise ValidationError("Draft must start with a DRAFT header and no extra prose.")
    if sum(1 for line in lines if line.strip() == "DRAFT") != 1:
        raise ValidationError("Draft must contain exactly one DRAFT document.")

    header: dict[str, str] = {}
    shots: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    block_key: str | None = None
    block_lines: list[str] = []

    def flush_block() -> None:
        nonlocal block_key, block_lines
        if current is None or block_key is None:
            block_lines = []
            block_key = None
            return
        current[block_key] = "\n".join(block_lines).strip()
        block_key = None
        block_lines = []

    for raw in lines:
        line = raw.strip()
        if not line or line == "DRAFT":
            if block_key:
                block_lines.append("")
            continue
        shot_match = SHOT_RE.match(line)
        if shot_match:
            flush_block()
            if current is not None:
                shots.append(current)
            current = {"order": int(shot_match.group(1))}
            continue
        header_match = HEADER_RE.match(line)
        if header_match and current is None:
            header[header_match.group(1)] = header_match.group(2).strip()
            continue
        if current is None:
            raise ValidationError(f"Unexpected draft line before the first shot: {line}")
        if header_match and header_match.group(1) in SHOT_KEYS:
            flush_block()
            key, value = header_match.group(1), header_match.group(2).strip()
            if value:
                current[key] = value
            else:
                block_key = key
                block_lines = []
            continue
        if block_key:
            block_lines.append(raw)
            continue
        raise ValidationError(f"Unexpected draft line: {line}")

    flush_block()
    if current is not None:
        shots.append(current)
    if not shots:
        raise ValidationError("Draft must include ordered shots.")

    required_header = ("episode_id", "title", "target_runtime_seconds")
    for key in required_header:
        if not str(header.get(key) or "").strip():
            raise ValidationError(f"Draft is missing '{key}'.")

    parsed_shots = []
    for shot in shots:
        parsed_shots.append(_normalize_shot(shot))

    try:
        runtime = float(header["target_runtime_seconds"])
    except ValueError as exc:
        raise ValidationError("target_runtime_seconds must be a number.") from exc

    storyboard = {
        "episode_id": header["episode_id"],
        "aspect_ratio": "9:16",
        "target_duration_seconds": runtime,
        "timing_status": "estimated",
        "script_version": header.get("revision") or "",
        "shots": parsed_shots,
        "captions": _captions_from_shots(parsed_shots),
    }
    validate_storyboard(storyboard)
    return {
        "header": header,
        "shots": parsed_shots,
        "storyboard": storyboard,
        "script": render_script(header, parsed_shots),
    }


def _normalize_shot(shot: dict[str, Any]) -> dict[str, Any]:
    order = int(shot["order"])
    shot_id = str(shot.get("id") or f"shot-{order:03d}")
    for key in ("start_seconds", "end_seconds", "beat", "visible_action", "image_prompt", "video_prompt"):
        if key not in shot or str(shot.get(key) or "").strip() == "":
            if key in {"start_seconds", "end_seconds"} and key in shot:
                continue
            raise ValidationError(f"Shot {order} is missing '{key}'.")
    try:
        start = float(shot["start_seconds"])
        end = float(shot["end_seconds"])
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Shot {order} needs numeric start_seconds and end_seconds.") from exc
    spoken = str(shot.get("spoken_text") or "").strip()
    silence = str(shot.get("silence") or "").strip()
    if "spoken_text" not in shot:
        raise ValidationError(f"Shot {order} is missing 'spoken_text'.")
    if "silence" not in shot:
        raise ValidationError(f"Shot {order} is missing 'silence'.")
    for line in spoken.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if SPEAKER_LABEL_RE.match(stripped) or STAGE_DIRECTION.match(stripped):
            raise ValidationError(
                f"Shot {order} spoken_text contains a speaker label or stage direction."
            )
    return {
        "id": shot_id,
        "order": order,
        "start_seconds": start,
        "end_seconds": end,
        "duration_seconds": end - start,
        "beat": str(shot["beat"]).strip(),
        "visible_action": str(shot["visible_action"]).strip(),
        "spoken_text": spoken,
        "silence": silence,
        "image_prompt": str(shot["image_prompt"]).strip(),
        "video_prompt": str(shot["video_prompt"]).strip(),
        "narration": spoken,
        "trim_start": 0,
        "trim_end": None,
    }


def _captions_from_shots(shots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    captions: list[dict[str, Any]] = []
    for shot in shots:
        lines = [line.strip() for line in str(shot.get("spoken_text") or "").splitlines() if line.strip()]
        if not lines:
            continue
        start = float(shot["start_seconds"])
        end = float(shot["end_seconds"])
        span = max(end - start, 0.4)
        step = span / (len(lines) + 1)
        for index, line in enumerate(lines, start=1):
            cap_start = start + step * index - min(0.3, step / 3)
            cap_end = min(end, cap_start + max(0.8, step))
            if cap_end <= cap_start:
                cap_end = cap_start + 0.4
            captions.append({"start": round(cap_start, 2), "end": round(cap_end, 2), "text": line})
    return captions


def render_script(header: dict[str, str], shots: list[dict[str, Any]]) -> str:
    lines = [
        f"# {header.get('episode_id')} {header.get('title')}",
        "",
        "Status: DRAFT. Not approved.",
        f"Revision: {header.get('revision') or 'unspecified'}",
        "Timing status: estimated. These times are not a timed read and not verified narration timing.",
        f"Target runtime seconds: {header.get('target_runtime_seconds')}",
        "",
    ]
    tts_lines: list[str] = []
    for shot in shots:
        lines.extend(
            [
                f"## Shot {shot['order']}",
                "",
                f"Estimated time: {shot['start_seconds']}-{shot['end_seconds']}s",
                f"Beat: {shot['beat']}",
                f"Visible action: {shot['visible_action']}",
                "Spoken text:",
                shot["spoken_text"] or "(none)",
                f"Silence: {shot['silence']}",
                "",
            ]
        )
        if shot["spoken_text"]:
            tts_lines.extend(shot["spoken_text"].splitlines())
    lines.extend(["## TTS script", "", *(tts_lines or ["(none)"]), ""])
    return "\n".join(lines)
