"""ffprobe-based output validation."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from engine.errors import AssemblyError


def probe_media(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise AssemblyError(f"Media file does not exist: {path}")
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise AssemblyError("ffprobe is not installed.")
    completed = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-print_format",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise AssemblyError(completed.stderr.strip() or f"ffprobe failed for {path}")
    return json.loads(completed.stdout)


def validate_output(
    path: Path,
    *,
    expected_width: int | None = None,
    expected_height: int | None = None,
    expected_fps: float | None = None,
    require_audio: bool = True,
) -> dict[str, Any]:
    payload = probe_media(path)
    streams = payload.get("streams") or []
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if not video:
        raise AssemblyError("Output has no video stream.")
    if require_audio and not audio:
        raise AssemblyError("Output has no audio stream.")

    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    codec = str(video.get("codec_name") or "")
    fps = _parse_fps(video.get("avg_frame_rate") or video.get("r_frame_rate"))
    duration = float((payload.get("format") or {}).get("duration") or 0)
    audio_duration = float(audio.get("duration") or duration) if audio else 0.0

    if expected_width and width != expected_width:
        raise AssemblyError(f"Width {width} != expected {expected_width}.")
    if expected_height and height != expected_height:
        raise AssemblyError(f"Height {height} != expected {expected_height}.")
    if expected_fps and abs(fps - expected_fps) > 0.2:
        raise AssemblyError(f"Frame rate {fps} != expected {expected_fps}.")
    if duration <= 0:
        raise AssemblyError("Final duration is missing or zero.")
    if require_audio and audio_duration <= 0:
        raise AssemblyError("Audio duration is missing or zero.")

    return {
        "path": str(path),
        "video_codec": codec,
        "audio_codec": str(audio.get("codec_name") or "") if audio else None,
        "width": width,
        "height": height,
        "fps": fps,
        "duration": duration,
        "audio_duration": audio_duration,
        "exists": True,
    }


def _parse_fps(value: str | None) -> float:
    if not value or value == "0/0":
        return 0.0
    if "/" in value:
        num, den = value.split("/", 1)
        if float(den) == 0:
            return 0.0
        return float(num) / float(den)
    return float(value)
