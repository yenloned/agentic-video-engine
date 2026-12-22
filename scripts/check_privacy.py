"""Fail if private workspace files would be published."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    if "workspace/" not in gitignore:
        print("workspace/ is not listed in .gitignore")
        return 1
    probe = subprocess.run(
        ["git", "check-ignore", "-q", "workspace/projects/example/project.yaml"],
        cwd=ROOT,
        check=False,
    )
    if probe.returncode != 0:
        print("git check-ignore did not ignore workspace files")
        return 1
    tracked = subprocess.run(
        ["git", "ls-files", "workspace", ".env", "credentials"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if tracked.stdout.strip():
        print("Private files are tracked:")
        print(tracked.stdout)
        return 1
    print("Privacy checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
