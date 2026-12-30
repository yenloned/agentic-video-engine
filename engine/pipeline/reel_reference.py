"""Muse handoff for private Instagram reel-style notes."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from engine.errors import ValidationError
from engine.io_utils import read_json, read_text, write_json, write_text
from engine.paths import templates_dir
from engine.privacy import scan_text_for_secrets
from engine.schemas.project import load_project_config

STYLE_RELATIVE = "references/reel-style.md"
PROMPT_RELATIVE = "references/muse-reel-prompt.md"
IMPORT_RELATIVE = "references/reel-reference-import.md"
STATUS_RELATIVE = "references/reel-reference-status.json"
PREVIOUS_RELATIVE = "references/reel-style.prev.md"
FORMAT_REFERENCE = "format-reference.md"
FORMAT_MARKER = "<!-- imported-from: muse-reel-reference -->"
PLACEHOLDER_MARKERS = (
    "Replace this placeholder after importing a Muse summary",
    "This public example does not include a real Instagram page",
)
REQUIRED_HEADINGS = (
    "# Reel style reference",
    "## Pages reviewed",
    "## Style patterns",
    "## Production needs",
    "## Do not copy",
)
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")


def load_reel_reference_config(project_path: Path) -> dict[str, Any]:
    project = load_project_config(project_path)
    raw = project.get("reel_reference")
    if raw is None:
        return {"required": False, "source": "muse", "pages": []}
    if not isinstance(raw, dict):
        raise ValidationError("reel_reference must be a mapping.")
    pages = [_normalize_page(item) for item in (raw.get("pages") or [])]
    return {
        "required": bool(raw.get("required")),
        "source": str(raw.get("source") or "muse").strip() or "muse",
        "pages": pages,
    }


def reel_reference_needed(config: dict[str, Any]) -> bool:
    return bool(config.get("required") or config.get("pages"))


def inspect_reel_reference(project_path: Path, root: Path | None = None) -> dict[str, Any]:
    config = load_reel_reference_config(project_path)
    missing: list[dict[str, str]] = []
    needed = reel_reference_needed(config)
    notes_ready = _notes_are_ready(project_path, root=root)
    if needed and not config["pages"]:
        missing.append(
            _item(
                "reel_reference_pages",
                "reel_reference is required but no Instagram pages are listed.",
                "Add at least one page handle under reel_reference.pages in project.yaml.",
            )
        )
    if needed and not notes_ready:
        missing.append(
            _item(
                "reel_style",
                "Imported Muse reel-style notes are missing.",
                "Export a Muse prompt with `agentic-video project reel-reference "
                f"{project_path.name} export-prompt`, paste it into Muse, then import the reply.",
            )
        )
    status = _read_status(project_path)
    return {
        "project_id": project_path.name,
        "needed": needed,
        "required": bool(config["required"]),
        "source": config["source"],
        "pages": config["pages"],
        "notes_ready": notes_ready,
        "status": status.get("status") or ("IMPORTED" if notes_ready else "MISSING"),
        "ready": not missing,
        "missing": missing,
        "next_action": (
            "Reel references are optional for this series."
            if not needed
            else (
                "Reel-style notes are ready."
                if not missing
                else "Stop. Collect Muse reel-style notes, import them, then run the check again."
            )
        ),
    }


def missing_reel_reference_items(project_path: Path, root: Path | None = None) -> list[dict[str, str]]:
    return list(inspect_reel_reference(project_path, root=root)["missing"])


def usable_reel_style_text(project_path: Path, root: Path | None = None) -> str | None:
    path = project_path / STYLE_RELATIVE
    if not path.is_file():
        return None
    text = read_text(path)
    if not text.strip() or _is_placeholder(text, root=root):
        return None
    return text


def export_muse_prompt(
    project_path: Path,
    *,
    pages: list[str] | None = None,
    urls: list[str] | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    config = load_reel_reference_config(project_path)
    resolved = _resolve_pages(config["pages"], pages or [], urls or [])
    if not resolved:
        raise ValidationError(
            "No Instagram pages are listed. Add reel_reference.pages in project.yaml "
            "or pass --page / --url."
        )
    project = load_project_config(project_path)
    prompt = _build_muse_prompt(project_path, project, resolved)
    prompt_path = project_path / PROMPT_RELATIVE
    write_text(prompt_path, prompt)
    status = {
        "status": "AWAITING_MANUAL_INPUT",
        "source": "muse",
        "pages": resolved,
        "prompt_path": str(prompt_path),
        "updated_at": _now(),
        "model_calls": 0,
    }
    write_json(project_path / STATUS_RELATIVE, status)
    return {
        "status": status["status"],
        "prompt_path": str(prompt_path),
        "prompt": prompt,
        "pages": resolved,
        "model_calls": 0,
        "footer": (
            "Paste this prompt into Muse, then save Muse's complete reply and import it. "
            "Do not paste an Instagram or Muse password."
        ),
    }


def import_muse_notes(project_path: Path, pasted: str, root: Path | None = None) -> dict[str, Any]:
    text = pasted.replace("\r\n", "\n").strip()
    if not text:
        raise ValidationError("Muse reel-reference paste is empty.")
    secrets = scan_text_for_secrets(text)
    if secrets:
        raise ValidationError(
            "Muse reel-reference paste looks like it contains secret material. Import stopped."
        )
    notes = _parse_muse_notes(text)
    config = load_reel_reference_config(project_path)
    status = _read_status(project_path)
    expected_pages = status.get("pages") or config["pages"]
    _assert_pages_mentioned(notes, expected_pages)
    rendered = _render_notes(notes)
    style_path = project_path / STYLE_RELATIVE
    if style_path.is_file() and not _is_placeholder(read_text(style_path), root=root):
        write_text(project_path / PREVIOUS_RELATIVE, read_text(style_path))
    write_text(style_path, rendered)
    write_text(project_path / IMPORT_RELATIVE, text + "\n")
    _write_format_reference(project_path, rendered)
    record = {
        "status": "IMPORTED",
        "source": "muse",
        "pages": expected_pages,
        "style_path": str(style_path),
        "updated_at": _now(),
        "approved": False,
    }
    write_json(project_path / STATUS_RELATIVE, record)
    return {
        "status": "IMPORTED",
        "style_path": str(style_path),
        "pages": expected_pages,
        "approved": False,
        "next_action": (
            "Reel-style notes are imported. They are not a script and not approval. "
            "Run project check, then continue authoring."
        ),
    }


def _build_muse_prompt(project_path: Path, project: dict[str, Any], pages: list[dict[str, str]]) -> str:
    page_lines = []
    for page in pages:
        handle = page["handle"]
        url = page.get("url") or f"https://www.instagram.com/{handle}/"
        page_lines.append(f"- @{handle} ({url})")
    language = str(project.get("language") or "").strip() or "the project language"
    aspect = str(project.get("aspect_ratio") or "9:16")
    sections = [
        "# Standalone Muse reel-style request",
        "",
        "You cannot read local files, Cursor chats, or this video project's private folders.",
        "Use only this prompt and what your Instagram connector can actually open.",
        "",
        "## 1. Task",
        "Summarize the reel style of the Instagram pages below.",
        "Connect Instagram in Muse with the official account flow if it is not already connected.",
        "Do not ask anyone to paste a password or token into chat.",
        "Do not write an episode script, choose a story topic, or invent spoken lines for a series.",
        "Do not publish, schedule, like, comment, or message on Instagram.",
        "",
        "## 2. Pages",
        *page_lines,
        "",
        "## 3. What to extract",
        f"Write the notes in {language}.",
        f"Assume the later videos will use aspect ratio {aspect}.",
        "Cover pacing, opening hooks, shot grammar, on-screen text, caption density, typical length,",
        "audio or music use, talking-to-camera versus visual storytelling, and production needs.",
        "If a page or reel cannot be opened, say so. Do not invent views, reach, saves, or unseen frames.",
        "Borrow techniques only. Do not copy plots, lines, catchphrases, faces, voices, branding, or designs.",
        "",
        "## 4. Output contract",
        "Return only Markdown with these headings, in this order:",
        "",
        "# Reel style reference",
        "source: muse",
        "pages: @handle, @handle",
        "",
        "## Pages reviewed",
        "## Style patterns",
        "## Production needs",
        "## Do not copy",
        "## Unverified limits",
        "",
        f"Project: {project_path.name}",
        "These notes will be imported as private technique references. They are not approval.",
    ]
    return "\n".join(sections).strip() + "\n"


def _parse_muse_notes(text: str) -> dict[str, str]:
    stripped = text.strip()
    if stripped.startswith("{"):
        return _parse_json_notes(stripped)
    return _parse_markdown_notes(stripped)


def _parse_json_notes(text: str) -> dict[str, str]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Muse reel-reference JSON is invalid: {exc}") from exc
    if not isinstance(data, dict):
        raise ValidationError("Muse reel-reference JSON must be an object.")
    notes = {
        "pages": _stringify(data.get("pages")),
        "pages_reviewed": _stringify(data.get("pages_reviewed")),
        "style_patterns": _stringify(data.get("style_patterns")),
        "production_needs": _stringify(data.get("production_needs")),
        "do_not_copy": _stringify(data.get("do_not_copy")),
        "unverified_limits": _stringify(data.get("unverified_limits")),
        "source_text": text,
    }
    _require_note_fields(notes)
    return notes


def _parse_markdown_notes(text: str) -> dict[str, str]:
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if first != "# Reel style reference":
        raise ValidationError("Muse notes must start with '# Reel style reference'.")
    for heading in REQUIRED_HEADINGS:
        if heading not in text:
            raise ValidationError(f"Muse notes are missing required heading: {heading}")
    if "Replace this placeholder" in text or "[BLANK]" in text:
        raise ValidationError("Muse notes still contain a placeholder.")
    sections = _split_markdown_sections(text)
    notes = {
        "pages": _header_value(text, "pages"),
        "pages_reviewed": sections.get("Pages reviewed", ""),
        "style_patterns": sections.get("Style patterns", ""),
        "production_needs": sections.get("Production needs", ""),
        "do_not_copy": sections.get("Do not copy", ""),
        "unverified_limits": sections.get("Unverified limits", ""),
        "source_text": text,
    }
    _require_note_fields(notes)
    return notes


def _require_note_fields(notes: dict[str, str]) -> None:
    for key in ("pages_reviewed", "style_patterns", "production_needs", "do_not_copy"):
        if not str(notes.get(key) or "").strip():
            raise ValidationError(f"Muse notes are missing content for {key.replace('_', ' ')}.")


def _render_notes(notes: dict[str, str]) -> str:
    pages = notes.get("pages") or ""
    parts = [
        "# Reel style reference",
        "",
        "source: muse",
    ]
    if pages:
        parts.append(f"pages: {pages}")
    parts.extend(
        [
            "",
            "## Pages reviewed",
            notes["pages_reviewed"].strip(),
            "",
            "## Style patterns",
            notes["style_patterns"].strip(),
            "",
            "## Production needs",
            notes["production_needs"].strip(),
            "",
            "## Do not copy",
            notes["do_not_copy"].strip(),
        ]
    )
    if notes.get("unverified_limits"):
        parts.extend(["", "## Unverified limits", notes["unverified_limits"].strip()])
    parts.extend(
        [
            "",
            "These notes are private technique references. They are not a script and not approval.",
            "",
        ]
    )
    return "\n".join(parts)


def _write_format_reference(project_path: Path, rendered: str) -> None:
    path = project_path / FORMAT_REFERENCE
    if path.is_file():
        current = read_text(path)
        if FORMAT_MARKER not in current:
            return
    write_text(path, f"{FORMAT_MARKER}\n\n{rendered}")


def _notes_are_ready(project_path: Path, root: Path | None = None) -> bool:
    return usable_reel_style_text(project_path, root=root) is not None


def _is_placeholder(text: str, root: Path | None = None) -> bool:
    normalized = _normalize(text)
    if any(marker in text for marker in PLACEHOLDER_MARKERS):
        return True
    template = templates_dir(root) / "reel-style.example.md"
    if template.is_file() and normalized == _normalize(template.read_text(encoding="utf-8")):
        return True
    return False


def _resolve_pages(
    configured: list[dict[str, str]],
    pages: list[str],
    urls: list[str],
) -> list[dict[str, str]]:
    resolved: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in [*configured, *pages, *urls]:
        page = item if isinstance(item, dict) else _normalize_page(item)
        handle = page["handle"]
        if handle in seen:
            continue
        seen.add(handle)
        resolved.append(page)
    return resolved


def _normalize_page(item: Any) -> dict[str, str]:
    if isinstance(item, dict):
        handle = str(item.get("handle") or "").strip()
        url = str(item.get("url") or "").strip()
        if not handle and url:
            handle = _handle_from_url(url)
        handle = handle.lstrip("@")
        if not HANDLE_RE.match(handle):
            raise ValidationError(f"Invalid Instagram page handle: {handle or item}")
        return {
            "handle": handle,
            "url": url or f"https://www.instagram.com/{handle}/",
        }
    text = str(item or "").strip()
    if not text:
        raise ValidationError("Instagram page handle is empty.")
    if "instagram.com/" in text:
        handle = _handle_from_url(text)
        return {"handle": handle, "url": text}
    handle = text.lstrip("@")
    if not HANDLE_RE.match(handle):
        raise ValidationError(f"Invalid Instagram page handle: {text}")
    return {"handle": handle, "url": f"https://www.instagram.com/{handle}/"}


def _handle_from_url(url: str) -> str:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    parts = [part for part in parsed.path.split("/") if part]
    if not parts:
        raise ValidationError(f"Could not read an Instagram handle from URL: {url}")
    handle = parts[0].lstrip("@")
    if handle in {"p", "reel", "reels", "stories"} and len(parts) > 1:
        raise ValidationError(
            "Use a profile URL or handle, not a single reel URL, unless the handle is included."
        )
    if not HANDLE_RE.match(handle):
        raise ValidationError(f"Invalid Instagram page handle: {handle}")
    return handle


def _assert_pages_mentioned(notes: dict[str, str], pages: list[dict[str, str]]) -> None:
    haystack = " ".join(
        [
            notes.get("pages") or "",
            notes.get("pages_reviewed") or "",
            notes.get("source_text") or "",
        ]
    ).lower()
    missing = [
        page["handle"]
        for page in pages
        if page.get("handle") and page["handle"].lower() not in haystack
    ]
    if missing:
        raise ValidationError(
            "Muse notes do not mention these requested pages: " + ", ".join(missing)
        )


def _read_status(project_path: Path) -> dict[str, Any]:
    path = project_path / STATUS_RELATIVE
    if not path.is_file():
        return {}
    data = read_json(path)
    return data if isinstance(data, dict) else {}


def _split_markdown_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current: str | None = None
    lines: list[str] = []
    for raw in text.splitlines():
        if raw.startswith("## "):
            if current is not None:
                sections[current] = "\n".join(lines).strip()
            current = raw[3:].strip()
            lines = []
            continue
        if current is not None:
            lines.append(raw)
    if current is not None:
        sections[current] = "\n".join(lines).strip()
    return sections


def _header_value(text: str, key: str) -> str:
    prefix = f"{key}:"
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith(prefix):
            return stripped.split(":", 1)[1].strip()
    return ""


def _stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(f"- {_stringify(item)}" for item in value)
    if isinstance(value, dict):
        return json.dumps(value, indent=2, ensure_ascii=False)
    return str(value).strip()


def _item(factor: str, detail: str, ask: str) -> dict[str, str]:
    return {"factor": factor, "detail": detail, "ask": ask}


def _normalize(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()
