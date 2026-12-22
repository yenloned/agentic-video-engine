"""Project-level character sheet checks, generation, and review."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.assets.versioning import next_version
from engine.errors import ApprovalError, BudgetError, RecoveryError, ValidationError
from engine.io_utils import read_json, read_text, read_yaml, write_json, write_yaml
from engine.providers.base import GenerationProvider
from engine.schemas.manifest import utc_now
from engine.schemas.project import load_project_config
from engine.state.recovery import TERMINAL_FAIL, TERMINAL_OK

SHEET_STORE = "character-sheets.json"
SHEET_DIR = "character-sheets"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def sheet_store_path(project_path: Path) -> Path:
    return project_path / "references" / SHEET_STORE


def load_sheet_store(project_path: Path) -> dict[str, Any]:
    path = sheet_store_path(project_path)
    if not path.is_file():
        return {
            "characters": {},
            "spend": {
                "approved": False,
                "estimated": None,
                "estimate_reliable": False,
                "estimate_source": None,
                "confirmed_spent": 0,
            },
        }
    data = read_json(path)
    if not isinstance(data, dict):
        raise ValidationError("character-sheets.json must be an object.")
    data.setdefault("characters", {})
    data.setdefault(
        "spend",
        {
            "approved": False,
            "estimated": None,
            "estimate_reliable": False,
            "estimate_source": None,
            "confirmed_spent": 0,
        },
    )
    return data


def save_sheet_store(project_path: Path, store: dict[str, Any]) -> None:
    write_json(sheet_store_path(project_path), store)


def inspect_character_sheets(project_path: Path) -> dict[str, Any]:
    config = load_project_config(project_path)
    characters = read_yaml(project_path / "characters.yaml").get("characters") or []
    store = load_sheet_store(project_path)
    required = bool(config.get("character_references_required"))
    reports = []
    missing = []
    for character in characters:
        char_id = str(character.get("id") or "")
        record = store["characters"].get(char_id) or {}
        existing = find_existing_sheet(project_path, char_id, character, record)
        approved = _approved_sheet_path(project_path, record)
        status = "NOT_REQUIRED"
        action = "none"
        selected = record.get("selected_version")
        approved_version = record.get("approved_version")
        if required:
            if approved and selected == approved_version:
                status = "APPROVED"
            elif existing:
                status = "REVIEW_REQUIRED"
                action = "approve_or_regen"
                missing.append(char_id)
            else:
                status = "MISSING"
                action = "first_time_generation"
                missing.append(char_id)
        reports.append(
            {
                "id": char_id,
                "name": character.get("name"),
                "status": status,
                "action": action,
                "sheet_path": str(approved or existing) if (approved or existing) else None,
                "selected_version": record.get("selected_version"),
                "approved_version": record.get("approved_version"),
            }
        )
    first_time = [item["id"] for item in reports if item["action"] == "first_time_generation"]
    review = [item["id"] for item in reports if item["action"] == "approve_or_regen"]
    return {
        "project_id": project_path.name,
        "required": required,
        "ready": (not required) or not missing,
        "characters": reports,
        "first_time_generation": first_time,
        "awaiting_review": review,
        "next_action": _next_action(required, first_time, review),
        "spend": store["spend"],
    }


def find_existing_sheet(
    project_path: Path,
    char_id: str,
    character: dict[str, Any],
    record: dict[str, Any],
) -> Path | None:
    selected = record.get("selected_version")
    versions = record.get("versions") or {}
    if selected and selected in versions:
        path = Path(str(versions[selected].get("path") or ""))
        if path.is_file():
            return path
    explicit = character.get("character_sheet") or ""
    if explicit:
        path = Path(str(explicit))
        if not path.is_absolute():
            path = project_path / path
        if path.is_file():
            return path
    references = project_path / "references"
    if references.is_dir():
        for path in references.iterdir():
            if (
                path.is_file()
                and path.suffix.lower() in IMAGE_SUFFIXES
                and path.stem in {f"{char_id}-sheet", f"{char_id}_sheet"}
            ):
                return path
        nested = references / SHEET_DIR / char_id
        if nested.is_dir():
            images = sorted(
                path
                for path in nested.iterdir()
                if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
            )
            if images:
                return images[-1]
    return None


def plan_character_sheets(
    project_path: Path,
    provider: GenerationProvider | None,
) -> dict[str, Any]:
    report = inspect_character_sheets(project_path)
    store = load_sheet_store(project_path)
    pending_regen = [
        char_id
        for char_id, record in store["characters"].items()
        if record.get("regen_requested")
    ]
    needed = list(dict.fromkeys(report["first_time_generation"] + pending_regen))
    if not needed:
        return {
            **report,
            "needed": [],
            "estimate_reliable": True,
            "estimated_credits": 0,
            "message": "No character sheet generation is pending.",
        }

    config = load_project_config(project_path)
    model = str((config.get("generation") or {}).get("image_model") or "").strip()
    if not model:
        raise ValidationError(
            "generation.image_model is empty. Discover live Higgsfield models before planning sheets."
        )
    if provider is None:
        raise ValidationError("A generation provider is required to estimate character sheet cost.")

    prompts = {char_id: build_sheet_prompt(project_path, char_id) for char_id in needed}
    total = 0.0
    reliable = True
    source = None
    for prompt in prompts.values():
        estimate = provider.estimate_cost(
            model,
            {"prompt": prompt, "aspect_ratio": config.get("aspect_ratio", "9:16")},
        )
        source = estimate.source
        if not estimate.reliable or estimate.credits is None:
            reliable = False
            break
        total += float(estimate.credits)

    store["spend"]["estimated"] = total if reliable else None
    store["spend"]["estimate_reliable"] = reliable
    store["spend"]["estimate_source"] = source
    store["spend"]["approved"] = False
    store["pending"] = needed
    store["prompts"] = prompts
    save_sheet_store(project_path, store)
    if not reliable:
        raise BudgetError("Reliable character sheet estimate unavailable. Paid generation is blocked.")
    budget = float((config.get("credits") or {}).get("per_episode_budget") or 0)
    if budget and total > budget:
        raise BudgetError(f"Estimated sheet cost {total} exceeds project budget {budget}.")
    return {
        **inspect_character_sheets(project_path),
        "needed": needed,
        "prompts": prompts,
        "estimated_credits": total,
        "estimate_reliable": True,
        "estimate_source": source,
        "message": "Stop and ask for spending permission before generating character sheets.",
    }


def approve_sheet_spend(project_path: Path) -> dict[str, Any]:
    store = load_sheet_store(project_path)
    if not store["spend"].get("estimate_reliable") or store["spend"].get("estimated") is None:
        raise ApprovalError("Cannot approve sheet spending until a reliable estimate is stored.")
    store["spend"]["approved"] = True
    store["spend"]["approved_at"] = utc_now()
    save_sheet_store(project_path, store)
    return store["spend"]


def generate_character_sheets(
    project_path: Path,
    provider: GenerationProvider,
    *,
    execute: bool = False,
    confirm_spend: bool = False,
) -> dict[str, Any]:
    store = load_sheet_store(project_path)
    needed = list(store.get("pending") or [])
    if not needed:
        report = inspect_character_sheets(project_path)
        needed = report["first_time_generation"]
    if not execute:
        return {
            "dry_run": True,
            "needed": needed,
            "message": (
                "Paid character sheet generation was not started. "
                "Re-run with --execute --confirm-spend after spending approval."
            ),
        }
    if not confirm_spend:
        raise ApprovalError("Paid character sheet generation requires --confirm-spend.")
    if not store["spend"].get("approved"):
        raise ApprovalError("Character sheet spending is not approved.")
    if not store["spend"].get("estimate_reliable") or store["spend"].get("estimated") is None:
        raise BudgetError("Reliable character sheet estimate unavailable. Paid generation is blocked.")

    config = load_project_config(project_path)
    model = str((config.get("generation") or {}).get("image_model") or "").strip()
    if not model:
        raise ValidationError("generation.image_model is empty.")

    generated = []
    for char_id in needed:
        generated.append(_generate_one_sheet(project_path, store, provider, char_id, model, config))
        store = load_sheet_store(project_path)
    store["pending"] = []
    store["spend"]["approved"] = False
    save_sheet_store(project_path, store)
    return {
        "dry_run": False,
        "generated": generated,
        "next_action": "Stop and ask the user to approve each sheet or request a regeneration.",
        "report": inspect_character_sheets(project_path),
    }


def approve_character_sheet(project_path: Path, char_id: str) -> dict[str, Any]:
    store = load_sheet_store(project_path)
    record = store["characters"].get(char_id)
    if not record or not record.get("selected_version"):
        existing = find_existing_sheet(
            project_path,
            char_id,
            _character(project_path, char_id),
            record or {},
        )
        if not existing:
            raise ApprovalError(f"No character sheet is available to approve for '{char_id}'.")
        record = _ensure_record(store, char_id)
        version = record.get("selected_version") or "v001"
        record["versions"].setdefault(version, {"approved": False, "path": str(existing)})
        record["selected_version"] = version
    version = record["selected_version"]
    entry = record["versions"][version]
    path = Path(str(entry.get("path") or ""))
    if not path.is_file():
        raise ApprovalError(f"Character sheet file is missing for '{char_id}'.")
    entry["approved"] = True
    record["approved_version"] = version
    record["status"] = "APPROVED"
    record["regen_requested"] = False
    store["characters"][char_id] = record
    save_sheet_store(project_path, store)
    _write_reference_image(project_path, char_id, path)
    return inspect_character_sheets(project_path)


def request_sheet_regen(
    project_path: Path,
    char_id: str,
    *,
    note: str,
    rewrite_description: str | None = None,
) -> dict[str, Any]:
    if not note.strip() and not (rewrite_description or "").strip():
        raise ValidationError("Regeneration needs a user opinion or rewritten character info.")
    store = load_sheet_store(project_path)
    record = _ensure_record(store, char_id)
    if rewrite_description and rewrite_description.strip():
        _rewrite_character_description(project_path, char_id, rewrite_description.strip())
    notes = list(record.get("user_notes") or [])
    if note.strip():
        notes.append({"at": utc_now(), "note": note.strip()})
    record["user_notes"] = notes
    record["regen_requested"] = True
    record["status"] = "REGEN_REQUESTED"
    store["characters"][char_id] = record
    store["spend"]["approved"] = False
    save_sheet_store(project_path, store)
    return {
        "character_id": char_id,
        "status": "REGEN_REQUESTED",
        "prompt": build_sheet_prompt(project_path, char_id),
        "next_action": "Plan the new sheet, ask for spending permission, then generate a new version.",
    }


def build_sheet_prompt(project_path: Path, char_id: str) -> str:
    character = _character(project_path, char_id)
    store = load_sheet_store(project_path)
    record = store["characters"].get(char_id) or {}
    art_style = ""
    art_path = project_path / "art-style.md"
    if art_path.is_file():
        art_style = read_text(art_path).strip()
    notes = [item.get("note") for item in record.get("user_notes") or [] if item.get("note")]
    visual = character.get("visual_lock") or {}
    parts = [
        f"Original character sheet for {character.get('name') or char_id}.",
        str(character.get("description") or "").strip(),
        f"Visual lock: {visual}." if visual else "",
        "Show a clear face and full figure on a plain background.",
        "Keep the design original. Do not copy an existing cartoon or real person.",
        art_style,
        ("User revision notes: " + " | ".join(notes)) if notes else "",
    ]
    return "\n".join(part for part in parts if part)


def missing_sheet_items(project_path: Path) -> list[dict[str, str]]:
    report = inspect_character_sheets(project_path)
    items = []
    for item in report["characters"]:
        if item["status"] == "MISSING":
            items.append(
                {
                    "factor": "character_sheet",
                    "detail": f"Character '{item['id']}' has no character sheet.",
                    "ask": (
                        f"No character sheet for '{item['id']}'. "
                        "Treat this as first-time generation, estimate the cost, "
                        "and ask for permission before Higgsfield generation."
                    ),
                }
            )
        elif item["status"] == "REVIEW_REQUIRED":
            items.append(
                {
                    "factor": "character_sheet",
                    "detail": f"Character '{item['id']}' has an unapproved character sheet.",
                    "ask": (
                        f"Review the character sheet for '{item['id']}'. "
                        "Approve it or request a regeneration with feedback."
                    ),
                }
            )
    return items


def _generate_one_sheet(
    project_path: Path,
    store: dict[str, Any],
    provider: GenerationProvider,
    char_id: str,
    model: str,
    config: dict[str, Any],
) -> dict[str, Any]:
    record = _ensure_record(store, char_id)
    pending_job = record.get("job") or {}
    if pending_job.get("status") == "submitting" and not pending_job.get("job_id"):
        raise RecoveryError(
            f"Character sheet submit for '{char_id}' has no job ID. Stop and ask the user."
        )
    version = next_version(record.get("versions") or {})
    prompt = build_sheet_prompt(project_path, char_id)
    params = {"prompt": prompt, "aspect_ratio": config.get("aspect_ratio", "9:16")}
    estimate = provider.estimate_cost(model, params)
    if not estimate.reliable or estimate.credits is None:
        raise BudgetError(f"No reliable cost estimate for character sheet '{char_id}'.")

    record["job"] = {
        "status": "submitting",
        "job_id": None,
        "model": model,
        "prompt": prompt,
        "submitted_at": utc_now(),
    }
    store["characters"][char_id] = record
    save_sheet_store(project_path, store)

    result = provider.generate_image(model, params)
    if not result.job_id:
        raise RecoveryError(
            f"Character sheet submit for '{char_id}' has no job ID. Stop and ask the user."
        )
    record["job"]["job_id"] = result.job_id
    record["job"]["status"] = result.status or "submitted"
    save_sheet_store(project_path, store)

    waited = provider.get_job_status(result.job_id)
    if str(waited.status).lower() not in TERMINAL_OK:
        waiter = getattr(provider, "wait_for_job", None)
        if callable(waiter):
            waited = waiter(result.job_id)
    if str(waited.status).lower() in TERMINAL_FAIL:
        raise ValidationError(f"Character sheet job failed for '{char_id}': {waited.status}")

    destination = project_path / "references" / SHEET_DIR / char_id / f"{version}.png"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValidationError(f"Refusing to overwrite character sheet {destination}.")
    provider.retrieve_asset(result.job_id, destination)
    if not destination.is_file():
        raise ValidationError(f"Character sheet file was not saved for '{char_id}'.")

    record["versions"][version] = {
        "approved": False,
        "path": str(destination),
        "job_id": result.job_id,
        "prompt": prompt,
    }
    record["selected_version"] = version
    record["status"] = "REVIEW_REQUIRED"
    record["regen_requested"] = False
    record["job"]["status"] = waited.status
    record["job"]["path"] = str(destination)
    store["characters"][char_id] = record
    store["spend"]["confirmed_spent"] = float(store["spend"].get("confirmed_spent") or 0) + float(
        estimate.credits
    )
    save_sheet_store(project_path, store)
    return {"id": char_id, "version": version, "path": str(destination)}


def _ensure_record(store: dict[str, Any], char_id: str) -> dict[str, Any]:
    record = store["characters"].setdefault(
        char_id,
        {
            "status": "MISSING",
            "selected_version": None,
            "approved_version": None,
            "versions": {},
            "user_notes": [],
            "regen_requested": False,
        },
    )
    record.setdefault("versions", {})
    return record


def _approved_sheet_path(project_path: Path, record: dict[str, Any]) -> Path | None:
    version = record.get("approved_version")
    if not version:
        return None
    entry = (record.get("versions") or {}).get(version) or {}
    path = Path(str(entry.get("path") or ""))
    if path.is_file() and entry.get("approved"):
        return path
    return None


def _character(project_path: Path, char_id: str) -> dict[str, Any]:
    characters = read_yaml(project_path / "characters.yaml").get("characters") or []
    for character in characters:
        if str(character.get("id") or "") == char_id:
            return character
    raise ValidationError(f"Unknown character id: {char_id}")


def _rewrite_character_description(project_path: Path, char_id: str, description: str) -> None:
    path = project_path / "characters.yaml"
    data = read_yaml(path)
    for character in data.get("characters") or []:
        if str(character.get("id") or "") == char_id:
            character["description"] = description
            write_yaml(path, data)
            return
    raise ValidationError(f"Unknown character id: {char_id}")


def _write_reference_image(project_path: Path, char_id: str, sheet_path: Path) -> None:
    path = project_path / "characters.yaml"
    data = read_yaml(path)
    relative = str(sheet_path.relative_to(project_path)).replace("\\", "/")
    for character in data.get("characters") or []:
        if str(character.get("id") or "") == char_id:
            refs = list(character.get("reference_images") or [])
            if relative not in refs:
                refs.append(relative)
            character["reference_images"] = refs
            character["character_sheet"] = relative
            write_yaml(path, data)
            return


def _next_action(required: bool, first_time: list[str], review: list[str]) -> str:
    if not required:
        return "Character sheets are not required for this project."
    if first_time:
        return (
            "Missing character sheets. Treat this as first-time generation. "
            "Estimate cost and ask for permission before Higgsfield generation."
        )
    if review:
        return "Stop and ask the user to approve each sheet or request a regeneration."
    return "Approved character sheets are in place."
