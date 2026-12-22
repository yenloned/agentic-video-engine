"""Never overwrite approved assets; always write a new version."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ValidationError
from engine.paths import validate_shot_id


def next_version(versions: dict[str, Any]) -> str:
    numbers = []
    for key in versions:
        if key.startswith("v") and key[1:].isdigit():
            numbers.append(int(key[1:]))
    nxt = (max(numbers) + 1) if numbers else 1
    return f"v{nxt:03d}"


def shot_asset_dir(episode_path: Path, kind: str, shot_id: str) -> Path:
    return episode_path / "assets" / kind / validate_shot_id(shot_id)


def version_path(episode_path: Path, kind: str, shot_id: str, version: str, suffix: str) -> Path:
    return shot_asset_dir(episode_path, kind, shot_id) / f"{version}{suffix}"


def ensure_shot_record(manifest: dict[str, Any], shot_id: str) -> dict[str, Any]:
    shots = manifest["assets"].setdefault("shots", {})
    record = shots.setdefault(
        shot_id,
        {
            "approved_version": None,
            "selected_version": None,
            "versions": {},
        },
    )
    return record


def register_asset(
    manifest: dict[str, Any],
    *,
    shot_id: str,
    kind: str,
    path: Path,
    job_id: str | None = None,
    version: str | None = None,
) -> str:
    record = ensure_shot_record(manifest, shot_id)
    version = version or next_version(record["versions"])
    existing = record["versions"].get(version)
    if existing and existing.get("approved"):
        raise ValidationError(f"Refusing to overwrite approved asset {shot_id} {version}.")
    entry = record["versions"].setdefault(
        version,
        {
            "approved": False,
            "job_ids": {},
            "paths": {},
            "retry_count": 0,
        },
    )
    if kind in entry["paths"] and entry["paths"][kind] != str(path):
        raise ValidationError(
            f"Refusing to overwrite existing {kind} for {shot_id} {version}."
        )
    entry["paths"][kind] = str(path)
    if job_id:
        entry["job_ids"][kind] = job_id
    record["selected_version"] = version
    return version


def mark_selected_approved(manifest: dict[str, Any]) -> None:
    for record in manifest["assets"].get("shots", {}).values():
        selected = record.get("selected_version")
        if not selected:
            continue
        version = record["versions"].get(selected)
        if version:
            version["approved"] = True
            record["approved_version"] = selected


def selected_asset_path(manifest: dict[str, Any], shot_id: str, kind: str) -> Path | None:
    record = manifest["assets"].get("shots", {}).get(shot_id)
    if not record:
        return None
    selected = record.get("selected_version")
    if not selected:
        return None
    version = record.get("versions", {}).get(selected) or {}
    path = (version.get("paths") or {}).get(kind)
    return Path(path) if path else None


def approved_versions_preserved(manifest: dict[str, Any], shot_id: str) -> list[str]:
    record = manifest["assets"].get("shots", {}).get(shot_id) or {}
    preserved = []
    for version, data in (record.get("versions") or {}).items():
        if data.get("approved"):
            preserved.append(version)
    return preserved
