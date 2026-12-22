"""Deterministic FFmpeg episode assembly."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from engine.assets.versioning import selected_asset_path
from engine.episodes import load_storyboard
from engine.errors import AssemblyError, ValidationError
from engine.io_utils import write_text
from engine.paths import temporary_dir
from engine.pipeline.validate import probe_media, validate_output
from engine.schemas.project import load_project_config
from engine.state.machine import transition
from engine.state.manifest_store import load_manifest, save_manifest


def assemble_episode(
    project_path: Path,
    episode_path: Path,
    *,
    root: Path | None = None,
) -> Path:
    config = load_project_config(project_path)
    storyboard = load_storyboard(episode_path)
    manifest = load_manifest(episode_path)
    if manifest["state"] not in {"REVIEW_REQUIRED", "FINAL_REVIEW", "ASSEMBLING", "COMPLETED"}:
        raise ValidationError(
            f"Assemble requires generated assets. Current state: {manifest['state']}."
        )
    if manifest["state"] != "ASSEMBLING":
        if manifest["state"] == "COMPLETED":
            transition(manifest, "FINAL_REVIEW")
        if manifest["state"] in {"REVIEW_REQUIRED", "FINAL_REVIEW"}:
            if manifest["state"] == "FINAL_REVIEW":
                transition(manifest, "REVIEW_REQUIRED")
            transition(manifest, "ASSEMBLING")
        save_manifest(episode_path, manifest)

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AssemblyError("ffmpeg is not installed.")

    width = int(config["output"]["width"])
    height = int(config["output"]["height"])
    fps = int(config["output"]["fps"])
    work = temporary_dir(root) / f"assemble-{manifest['project_id']}-{manifest['episode_id']}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    narration_paths: list[Path] = []
    try:
        for shot in storyboard["shots"]:
            video = selected_asset_path(manifest, shot["id"], "video")
            if video is None or not video.is_file():
                raise AssemblyError(f"Missing selected video for {shot['id']}.")
            trimmed = work / f"{shot['id']}.mp4"
            _normalize_clip(
                ffmpeg,
                source=video,
                destination=trimmed,
                width=width,
                height=height,
                fps=fps,
                trim_start=float(shot.get("trim_start") or 0),
                trim_end=shot.get("trim_end"),
                duration=float(shot["duration_seconds"]),
            )
            clip_paths.append(trimmed)
            audio = selected_asset_path(manifest, shot["id"], "audio")
            narration_paths.append(audio if audio and audio.is_file() else Path())

        silent_video = work / "video_silent.mp4"
        _concat_videos(ffmpeg, clip_paths, silent_video, work)

        narration = work / "narration.wav"
        _concat_narration(ffmpeg, narration_paths, clip_paths, narration, work)

        mixed = work / "mixed.mp4"
        music = _optional_track(project_path, "music")
        sfx = _optional_track(project_path, "sfx")
        _mix_audio(ffmpeg, silent_video, narration, mixed, music=music, sfx=sfx)

        captions = storyboard.get("captions") or []
        output = episode_path / "assembly" / "episode.mp4"
        output.parent.mkdir(parents=True, exist_ok=True)
        if captions:
            srt = work / "captions.srt"
            write_text(srt, _to_srt(captions))
            _burn_subtitles(ffmpeg, mixed, srt, output, work)
        else:
            shutil.copyfile(mixed, output)

        report = validate_output(
            output,
            expected_width=width,
            expected_height=height,
            expected_fps=float(fps),
            require_audio=True,
        )
        manifest["assembly"] = {"output_path": str(output), "validated": True, "probe": report}
        if manifest["state"] == "ASSEMBLING":
            transition(manifest, "FINAL_REVIEW")
        save_manifest(episode_path, manifest)
        return output
    except Exception:
        if manifest["state"] == "ASSEMBLING":
            transition(manifest, "FAILED")
            save_manifest(episode_path, manifest)
        raise


def export_episode(project_path: Path, episode_path: Path, destination: Path | None = None) -> Path:
    manifest = load_manifest(episode_path)
    if not manifest["approvals"]["final"].get("approved"):
        raise ValidationError("Final export requires Gate 4 approval.")
    source = Path((manifest.get("assembly") or {}).get("output_path") or "")
    if not source.is_file():
        raise AssemblyError("No assembled episode is available to export.")
    validate_output(source, require_audio=True)
    target = destination or (project_path / "outputs" / f"{manifest['episode_id']}.mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    return target


def _run(command: list[str], cwd: Path | None = None) -> None:
    completed = subprocess.run(command, capture_output=True, text=True, cwd=cwd, check=False)
    if completed.returncode != 0:
        raise AssemblyError(completed.stderr.strip() or "FFmpeg command failed.")


def _normalize_clip(
    ffmpeg: str,
    *,
    source: Path,
    destination: Path,
    width: int,
    height: int,
    fps: int,
    trim_start: float,
    trim_end: float | None,
    duration: float,
) -> None:
    filters = [
        f"scale={width}:{height}:force_original_aspect_ratio=decrease",
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
        f"fps={fps}",
        "setsar=1",
        "format=yuv420p",
    ]
    command = [ffmpeg, "-y", "-i", str(source)]
    if trim_start:
        command.extend(["-ss", f"{trim_start:.3f}"])
    end = float(trim_end) if trim_end not in (None, "") else duration
    command.extend(
        [
            "-t",
            f"{max(end - trim_start, 0.1):.3f}",
            "-an",
            "-vf",
            ",".join(filters),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(destination),
        ]
    )
    _run(command)


def _concat_videos(ffmpeg: str, clips: list[Path], destination: Path, work: Path) -> None:
    listing = work / "clips.txt"
    lines = [f"file '{path.resolve().as_posix()}'" for path in clips]
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _run(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(destination),
        ]
    )


def _concat_narration(
    ffmpeg: str,
    narration_paths: list[Path],
    clips: list[Path],
    destination: Path,
    work: Path,
) -> None:
    padded: list[Path] = []
    for index, (audio, clip) in enumerate(zip(narration_paths, clips, strict=True)):
        duration = float(probe_media(clip)["format"]["duration"])
        out = work / f"narration-{index:03d}.wav"
        if audio and audio.is_file():
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(audio),
                    "-af",
                    f"apad=whole_dur={duration:.3f}",
                    "-t",
                    f"{duration:.3f}",
                    "-ar",
                    "48000",
                    "-ac",
                    "2",
                    str(out),
                ]
            )
        else:
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"anullsrc=r=48000:cl=stereo:d={duration:.3f}",
                    str(out),
                ]
            )
        padded.append(out)
    listing = work / "narration.txt"
    listing.write_text(
        "\n".join(f"file '{path.resolve().as_posix()}'" for path in padded) + "\n",
        encoding="utf-8",
    )
    _run(
        [
            ffmpeg,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(destination),
        ]
    )


def _mix_audio(
    ffmpeg: str,
    video: Path,
    narration: Path,
    destination: Path,
    *,
    music: Path | None,
    sfx: Path | None,
) -> None:
    inputs = ["-i", str(video), "-i", str(narration)]
    filter_parts = ["[1:a]volume=1.0[nar]"]
    mix_labels = ["[nar]"]
    next_index = 2
    if music:
        inputs.extend(["-i", str(music)])
        filter_parts.append(f"[{next_index}:a]volume=0.25[mus]")
        mix_labels.append("[mus]")
        next_index += 1
    if sfx:
        inputs.extend(["-i", str(sfx)])
        filter_parts.append(f"[{next_index}:a]volume=0.6[sfx]")
        mix_labels.append("[sfx]")
    mix = "".join(mix_labels) + f"amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0[a]"
    command = [
        ffmpeg,
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts + [mix]),
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(destination),
    ]
    _run(command)


def _burn_subtitles(ffmpeg: str, source: Path, srt: Path, destination: Path, work: Path) -> None:
    local_srt = work / "captions.srt"
    if srt.resolve() != local_srt.resolve():
        shutil.copyfile(srt, local_srt)
    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            source.name,
            "-vf",
            "subtitles=captions.srt",
            "-c:v",
            "libx264",
            "-c:a",
            "copy",
            destination.name if destination.parent == work else str(destination),
        ],
        cwd=work,
    )
    if destination.parent != work:
        produced = work / destination.name
        if produced.is_file() and produced.resolve() != destination.resolve():
            shutil.move(str(produced), destination)


def _optional_track(project_path: Path, name: str) -> Path | None:
    for suffix in (".wav", ".mp3", ".aac", ".m4a"):
        candidate = project_path / "references" / f"{name}{suffix}"
        if candidate.is_file():
            return candidate
    return None


def _to_srt(captions: list[dict]) -> str:
    blocks = []
    for index, caption in enumerate(captions, start=1):
        blocks.append(
            f"{index}\n{_ts(float(caption['start']))} --> {_ts(float(caption['end']))}\n{caption['text']}\n"
        )
    return "\n".join(blocks)


def _ts(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, rem = divmod(millis, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"
