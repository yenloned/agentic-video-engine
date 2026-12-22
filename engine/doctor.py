"""Local environment checks. Paid generation is never invoked here."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from engine.paths import ensure_workspace, repo_root
from engine.privacy import missing_gitignore_entries
from engine.providers.higgsfield.cli_runner import resolve_cli


def _which_version(binary: str) -> tuple[bool, str]:
    path = shutil.which(binary)
    if not path:
        return False, f"{binary} not found on PATH"
    try:
        completed = subprocess.run(
            [binary, "-version"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        first = (completed.stdout or completed.stderr or "").splitlines()
        return True, first[0] if first else path
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def run_doctor(root: Path | None = None) -> dict[str, object]:
    repo = root or repo_root()
    ensure_workspace(repo)
    ffmpeg_ok, ffmpeg_detail = _which_version("ffmpeg")
    ffprobe_ok, ffprobe_detail = _which_version("ffprobe")
    missing = missing_gitignore_entries(repo)
    cli = resolve_cli()
    python_ok = sys.version_info >= (3, 11)
    checks = {
        "python": {
            "ok": python_ok,
            "detail": sys.version.split()[0],
        },
        "ffmpeg": {"ok": ffmpeg_ok, "detail": ffmpeg_detail},
        "ffprobe": {"ok": ffprobe_ok, "detail": ffprobe_detail},
        "gitignore": {
            "ok": not missing,
            "detail": "ok" if not missing else "missing: " + ", ".join(missing),
        },
        "workspace": {
            "ok": (repo / "workspace").is_dir(),
            "detail": str(repo / "workspace"),
        },
        "higgsfield_cli": {
            "ok": bool(cli),
            "detail": cli or "not installed (optional until paid generation)",
        },
        "higgsfield_connection": {
            "ok": False,
            "detail": "UNTESTED until `higgsfield auth login` and workspace selection succeed",
        },
    }
    if cli:
        from engine.providers.higgsfield.adapter import HiggsfieldCLIProvider

        status = HiggsfieldCLIProvider().check_connection()
        checks["higgsfield_connection"] = {
            "ok": status.status == "VERIFIED",
            "detail": f"{status.status}: {status.detail}",
        }
    checks["offline_ready"] = all(
        checks[name]["ok"] for name in ("python", "ffmpeg", "ffprobe", "gitignore", "workspace")
    )
    return checks
