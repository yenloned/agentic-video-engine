"""Persistent private ledger of story candidates used as generation exclusions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from engine.episodes import DEFAULT_SCRIPT
from engine.io_utils import read_json, read_text, write_json
from engine.schemas.claude_story import SIGNATURE_FIELDS
from engine.state.manifest_store import load_manifest

LEDGER_NAME = "candidate-ledger.json"
LEDGER_VERSION = "1"


def ledger_path(project_path: Path) -> Path:
    return project_path / "history" / LEDGER_NAME


def load_ledger(project_path: Path) -> dict[str, Any]:
    path = ledger_path(project_path)
    if not path.is_file():
        return {"schema_version": LEDGER_VERSION, "candidates": []}
    data = read_json(path)
    if not isinstance(data, dict):
        return {"schema_version": LEDGER_VERSION, "candidates": []}
    data.setdefault("schema_version", LEDGER_VERSION)
    data.setdefault("candidates", [])
    return data


def save_ledger(project_path: Path, ledger: dict[str, Any]) -> None:
    write_json(ledger_path(project_path), ledger)


def refresh_ledger(project_path: Path) -> dict[str, Any]:
    ledger = load_ledger(project_path)
    known = {str(item.get("candidate_id")) for item in ledger["candidates"] if item.get("candidate_id")}
    for discovered in _discover_episode_candidates(project_path):
        candidate_id = str(discovered["candidate_id"])
        existing = _find(ledger, candidate_id)
        if existing is None:
            ledger["candidates"].append(discovered)
            known.add(candidate_id)
        else:
            _merge_discovered(existing, discovered)
    save_ledger(project_path, ledger)
    return ledger


def record_candidate(
    project_path: Path,
    candidate: dict[str, Any],
    *,
    status: str,
) -> dict[str, Any]:
    ledger = refresh_ledger(project_path)
    entry = _normalize_candidate(candidate, status=status)
    existing = _find(ledger, entry["candidate_id"])
    if existing is None:
        ledger["candidates"].append(entry)
    else:
        existing.update({key: value for key, value in entry.items() if value not in (None, "", [])})
        existing["status"] = status
    save_ledger(project_path, ledger)
    return entry


def ledger_fingerprint(ledger: dict[str, Any]) -> str:
    payload = json.dumps(ledger.get("candidates") or [], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def exclusion_entries(ledger: dict[str, Any], *, revision_target: str | None = None) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for item in ledger.get("candidates") or []:
        candidate_id = str(item.get("candidate_id") or "")
        if revision_target and candidate_id == revision_target:
            continue
        signature = item.get("story_signature") if isinstance(item.get("story_signature"), dict) else {}
        key = _signature_key(signature) or candidate_id
        current = grouped.get(key)
        if current is None:
            grouped[key] = dict(item)
            grouped[key]["grouped_candidate_ids"] = [candidate_id]
            title = str(item.get("title") or "").strip()
            grouped[key]["grouped_titles"] = [title] if title else []
        else:
            current["grouped_candidate_ids"].append(candidate_id)
            title = str(item.get("title") or "").strip()
            if title and title not in current.get("grouped_titles", []):
                current.setdefault("grouped_titles", []).append(title)
            if item.get("ending") and item.get("ending") != current.get("ending"):
                current.setdefault("alternate_endings", []).append(item.get("ending"))
            if item.get("status") and item.get("status") != current.get("status"):
                current.setdefault("grouped_statuses", [current.get("status")]).append(item.get("status"))
    return list(grouped.values())


def compact_exclusions(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    compacted: list[dict[str, Any]] = []
    for item in entries:
        row = dict(item)
        if not row.get("incomplete"):
            row.pop("source_excerpt", None)
        compacted.append(row)
    return compacted


def signature_overlaps_ledger(
    signature: dict[str, Any],
    ledger: dict[str, Any],
    *,
    revision_target: str | None = None,
) -> str | None:
    key = _signature_key(signature if isinstance(signature, dict) else {})
    if not key:
        return None
    for item in exclusion_entries(ledger, revision_target=revision_target):
        other = item.get("story_signature") if isinstance(item.get("story_signature"), dict) else {}
        if _signature_key(other) == key:
            return str(item.get("candidate_id") or item.get("title") or "ledger candidate")
    return None


def candidate_from_response(
    response: dict[str, Any],
    *,
    episode_id: str,
    revision: str | None,
    status: str,
) -> dict[str, Any]:
    signature = response.get("story_signature") if isinstance(response.get("story_signature"), dict) else {}
    ending = ""
    shots = response.get("shots") or []
    if shots:
        last = shots[-1]
        ending = str(last.get("beat") or last.get("visible_action") or "")
    return {
        "candidate_id": str(response.get("request_id") or f"{episode_id}-{revision or 'unassigned'}"),
        "episode_id": episode_id,
        "revision": revision,
        "status": status,
        "title": response.get("title"),
        "story_signature": {field: signature.get(field) for field in SIGNATURE_FIELDS},
        "ending": ending,
        "incomplete": False,
    }


def _discover_episode_candidates(project_path: Path) -> list[dict[str, Any]]:
    episodes_dir = project_path / "episodes"
    if not episodes_dir.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for episode_path in sorted(path for path in episodes_dir.iterdir() if path.is_dir()):
        found.extend(_episode_candidates(episode_path))
    return found


def _episode_candidates(episode_path: Path) -> list[dict[str, Any]]:
    status = _episode_status(episode_path)
    items: list[dict[str, Any]] = []
    # Unimported paste files stay out of the ledger until import-response accepts them.
    response_files = sorted(episode_path.glob("claude-response.json"))
    for path in response_files:
        try:
            data = read_json(path)
        except Exception:
            continue
        if isinstance(data, dict) and data.get("story_signature"):
            items.append(
                candidate_from_response(
                    data,
                    episode_id=episode_path.name,
                    revision=str(data.get("base_revision") or ""),
                    status=status,
                )
            )
    script_path = episode_path / "script.md"
    current_revision = _current_revision_id(episode_path)
    if script_path.is_file():
        script = read_text(script_path)
        if _usable_script(script):
            items.append(_incomplete_from_script(episode_path, script, status, current_revision))
    for versioned in sorted(episode_path.glob("script.v*.md")):
        revision = versioned.name.removeprefix("script.").removesuffix(".md")
        if revision == current_revision:
            continue
        script = read_text(versioned)
        if _usable_script(script):
            items.append(_incomplete_from_script(episode_path, script, status, revision))
    return items


def _usable_script(script: str) -> bool:
    stripped = script.strip()
    return bool(stripped) and stripped != DEFAULT_SCRIPT.strip() and "Replace this placeholder" not in script


def _current_revision_id(episode_path: Path) -> str:
    manifest = _safe_manifest(episode_path)
    return f"v{int((manifest or {}).get('script_version') or 1):03d}"


def _incomplete_from_script(
    episode_path: Path,
    script: str,
    status: str,
    revision: str | None = None,
) -> dict[str, Any]:
    title = ""
    for line in script.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    revision = revision or _current_revision_id(episode_path)
    signature = {}
    incomplete = True
    stored_paths = [episode_path / f"story-signature.{revision}.json"]
    if revision == _current_revision_id(episode_path):
        stored_paths.insert(0, episode_path / "story-signature.json")
    for stored in stored_paths:
        if not stored.is_file():
            continue
        data = read_json(stored)
        if isinstance(data, dict):
            signature = {field: data.get(field) for field in SIGNATURE_FIELDS}
            incomplete = any(not str(signature.get(field) or "").strip() for field in SIGNATURE_FIELDS)
            break
    excerpt = "\n".join(script.splitlines()[:12]).strip()
    return {
        "candidate_id": f"{episode_path.name}-{revision}",
        "episode_id": episode_path.name,
        "revision": revision,
        "status": status,
        "title": title,
        "story_signature": signature,
        "ending": "",
        "incomplete": incomplete,
        "source_excerpt": excerpt if incomplete else "",
    }


def _episode_status(episode_path: Path) -> str:
    manifest = _safe_manifest(episode_path)
    if not manifest:
        return "unknown"
    if (manifest.get("approvals") or {}).get("final", {}).get("approved"):
        return "published" if manifest.get("state") == "COMPLETED" else "approved"
    if (manifest.get("approvals") or {}).get("script", {}).get("approved"):
        return "approved"
    state = str(manifest.get("state") or "DRAFT")
    if state == "FAILED":
        return "rejected"
    return "unapproved_draft"


def _safe_manifest(episode_path: Path) -> dict[str, Any] | None:
    try:
        return load_manifest(episode_path)
    except Exception:
        return None


def _normalize_candidate(candidate: dict[str, Any], *, status: str) -> dict[str, Any]:
    signature = candidate.get("story_signature") if isinstance(candidate.get("story_signature"), dict) else {}
    incomplete = bool(candidate.get("incomplete")) or any(
        not str(signature.get(field) or "").strip() for field in SIGNATURE_FIELDS
    )
    return {
        "candidate_id": str(candidate.get("candidate_id") or candidate.get("request_id") or "").strip(),
        "episode_id": candidate.get("episode_id"),
        "revision": candidate.get("revision"),
        "status": status,
        "title": candidate.get("title") or "",
        "story_signature": {field: signature.get(field) or "" for field in SIGNATURE_FIELDS},
        "ending": candidate.get("ending") or "",
        "incomplete": incomplete,
        "source_excerpt": candidate.get("source_excerpt") or "",
    }


def _find(ledger: dict[str, Any], candidate_id: str) -> dict[str, Any] | None:
    for item in ledger.get("candidates") or []:
        if str(item.get("candidate_id") or "") == candidate_id:
            return item
    return None


def _merge_discovered(existing: dict[str, Any], discovered: dict[str, Any]) -> None:
    for key, value in discovered.items():
        if key == "status" and existing.get("status") in {"rejected", "abandoned", "temporary"}:
            continue
        if existing.get(key) in (None, "", [], {}) and value not in (None, "", [], {}):
            existing[key] = value
    if discovered.get("status") in {"approved", "published"}:
        existing["status"] = discovered["status"]


def _signature_key(signature: dict[str, Any]) -> str:
    parts = [str(signature.get(field) or "").strip().lower() for field in SIGNATURE_FIELDS]
    if not any(parts):
        return ""
    return "|".join(parts)
