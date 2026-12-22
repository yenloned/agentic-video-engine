"""Safe subprocess wrapper around the official Higgsfield CLI.

The adapter calls only documented commands from `higgsfield --help` and the
official CLI README. It never invokes `higgsfield auth token` and never prints
credentials.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any

from engine.errors import AuthRequiredError, ProviderError

SECRET_FLAGS = {"token", "password", "api-key", "api_key"}


def resolve_cli() -> str | None:
    override = os.environ.get("HIGGSFIELD_CLI")
    if override:
        return override
    return shutil.which("higgsfield")


def run_cli(
    args: list[str],
    *,
    timeout: int = 120,
    json_output: bool = True,
) -> Any:
    binary = resolve_cli()
    if not binary:
        raise ProviderError(
            "Higgsfield CLI was not found. Install it with "
            "`npm install -g @higgsfield/cli`, then run `higgsfield auth login`. "
            "Do not use the Hugging Face `hf` command; that is a different tool."
        )
    if any(part in SECRET_FLAGS for part in args):
        raise ProviderError("Refusing to run a CLI command that could expose credentials.")

    command = [binary, *args]
    if json_output and "--json" not in command:
        command.append("--json")

    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ProviderError(f"Higgsfield CLI timed out: {' '.join(args)}") from exc

    stdout = (completed.stdout or "").strip()
    stderr = _redact(completed.stderr or "")
    combined = f"{stdout}\n{stderr}".strip()

    if completed.returncode != 0:
        lowered = combined.lower()
        if any(
            marker in lowered
            for marker in (
                "not authenticated",
                "session expired",
                "auth login",
                "no workspace selected",
            )
        ):
            raise AuthRequiredError(
                "Higgsfield authentication is required. Run `higgsfield auth login` "
                "and select a billing workspace with `higgsfield workspace list` / "
                "`higgsfield workspace set <workspace_id>`. Do not paste tokens into chat."
            )
        raise ProviderError(_redact(combined) or f"Higgsfield CLI failed: {' '.join(args)}")

    if not json_output:
        return _redact(stdout)
    if not stdout:
        return {}
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        return {"raw": _redact(stdout)}


def _redact(text: str) -> str:
    redacted = text
    for marker in ("Bearer ", "gho_", "ghp_", "github_pat_"):
        if marker in redacted:
            redacted = redacted.replace(marker, "[redacted] ")
    return redacted
