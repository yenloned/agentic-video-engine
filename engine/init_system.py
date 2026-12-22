"""Create the private workspace and report next setup steps."""

from __future__ import annotations

from pathlib import Path

from engine.doctor import run_doctor
from engine.paths import ensure_workspace, repo_root
from engine.privacy import assert_workspace_ignored


def initialize(root: Path | None = None) -> dict[str, object]:
    repo = root or repo_root()
    workspace = ensure_workspace(repo)
    assert_workspace_ignored(repo)
    doctor = run_doctor(repo)
    return {
        "workspace": str(workspace),
        "doctor": doctor,
        "next_steps": [
            "Connect Higgsfield from the Cursor Marketplace, or install the official CLI "
            "and run higgsfield auth login.",
            "Create a private project: agentic-video project create my-series",
            "Do not paste passwords or tokens into Agent chat.",
        ],
    }
