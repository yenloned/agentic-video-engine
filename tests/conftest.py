from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from engine.paths import repo_root as real_repo_root


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    source = real_repo_root()
    for name in (".gitignore", "pyproject.toml"):
        shutil.copyfile(source / name, tmp_path / name)
    shutil.copytree(source / "templates", tmp_path / "templates")
    (tmp_path / "engine").mkdir()
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    monkeypatch.setenv("AGENTIC_VIDEO_ROOT", str(tmp_path))
    return tmp_path


def run_ffmpeg(args: list[str]) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        pytest.skip("ffmpeg is required for this test")
    completed = subprocess.run([ffmpeg, "-y", *args], capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr)


def make_color_clip(path: Path, color: str, duration: float = 1.0, size: str = "320x568") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}:d={duration}:r=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ]
    )
    return path


def make_tone(path: Path, duration: float = 1.0, freq: int = 440) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:duration={duration}",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(path),
        ]
    )
    return path
