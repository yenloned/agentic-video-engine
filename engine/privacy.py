"""Privacy checks that keep creative work out of the public repository."""

from __future__ import annotations

import subprocess
from pathlib import Path

from engine.errors import PrivacyError
from engine.paths import repo_root, workspace_dir

REQUIRED_GITIGNORE_ENTRIES = (
    "workspace/",
    ".env",
    ".env.*",
    "!.env.example",
    "credentials/",
    "secrets/",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "__pycache__/",
    ".pytest_cache/",
    ".venv/",
    "venv/",
    "dist/",
    "build/",
    "*.egg-info/",
    ".DS_Store",
)

SECRET_PATTERNS = (
    "ghp_",
    "gho_",
    "github_pat_",
    "sk-",
    "HF_API_KEY",
    "BEGIN PRIVATE KEY",
    "BEGIN RSA PRIVATE KEY",
)


def gitignore_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / ".gitignore"


def read_gitignore(root: Path | None = None) -> str:
    path = gitignore_path(root)
    if not path.is_file():
        raise PrivacyError(".gitignore is missing.")
    return path.read_text(encoding="utf-8")


def missing_gitignore_entries(root: Path | None = None) -> list[str]:
    text = read_gitignore(root)
    missing = []
    for entry in REQUIRED_GITIGNORE_ENTRIES:
        if entry not in text.splitlines() and entry not in text:
            missing.append(entry)
    return missing


def is_git_repo(root: Path | None = None) -> bool:
    git_dir = (root or repo_root()) / ".git"
    return git_dir.exists()


def git_check_ignore(path: Path, root: Path | None = None) -> bool:
    repo = root or repo_root()
    if not is_git_repo(repo):
        # Fall back to the required ignore rule when Git is not initialized yet.
        return "workspace/" in read_gitignore(repo)
    result = subprocess.run(
        ["git", "check-ignore", "-q", str(path)],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0


def assert_workspace_ignored(root: Path | None = None) -> None:
    repo = root or repo_root()
    missing = missing_gitignore_entries(repo)
    if missing:
        raise PrivacyError("Missing .gitignore entries: " + ", ".join(missing))
    workspace = workspace_dir(repo)
    probe = workspace / "projects" / ".privacy-probe"
    if not git_check_ignore(workspace, repo) and not git_check_ignore(probe, repo):
        # git check-ignore on a missing path still works for ignored prefixes.
        ignored = git_check_ignore(Path("workspace/projects/example"), repo)
        if not ignored:
            raise PrivacyError("workspace/ is not ignored by Git.")


def scan_text_for_secrets(text: str) -> list[str]:
    hits = []
    for pattern in SECRET_PATTERNS:
        if pattern in text:
            hits.append(pattern)
    return hits
