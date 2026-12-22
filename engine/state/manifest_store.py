"""Disk persistence for episode manifests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.errors import ValidationError
from engine.io_utils import read_json, write_json
from engine.schemas.manifest import utc_now, validate_manifest


def manifest_path(episode_path: Path) -> Path:
    return episode_path / "manifest.json"


def load_manifest(episode_path: Path) -> dict[str, Any]:
    path = manifest_path(episode_path)
    if not path.is_file():
        raise ValidationError(f"Manifest not found: {path}")
    return validate_manifest(read_json(path))


def save_manifest(episode_path: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    manifest = validate_manifest(manifest)
    manifest["timestamps"]["updated_at"] = utc_now()
    write_json(manifest_path(episode_path), manifest)
    return manifest
