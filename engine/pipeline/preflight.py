"""Build a generation plan and credit estimate without spending credits."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.credits.budget import record_estimate
from engine.episodes import load_storyboard
from engine.errors import BudgetError, ValidationError
from engine.io_utils import read_yaml
from engine.pipeline.narration import assert_single_narrator, tts_payload
from engine.providers.base import GenerationProvider
from engine.schemas.project import load_project_config
from engine.state.manifest_store import load_manifest, save_manifest


def build_preflight(
    project_path: Path,
    episode_path: Path,
    provider: GenerationProvider | None = None,
) -> dict[str, Any]:
    config = load_project_config(project_path)
    storyboard = load_storyboard(episode_path)
    narrator = read_yaml(project_path / "narrator.yaml")
    assert_single_narrator(config, narrator, storyboard)
    manifest = load_manifest(episode_path)
    generation = config.get("generation") or {}
    image_model = str(generation.get("image_model") or "").strip()
    video_model = str(generation.get("video_model") or "").strip()
    audio_model = str(generation.get("audio_model") or "").strip()

    items: list[dict[str, Any]] = []
    for shot in storyboard["shots"]:
        if shot.get("image_prompt"):
            items.append(
                {
                    "kind": "image",
                    "shot_id": shot["id"],
                    "model": image_model,
                    "params": {
                        "prompt": shot["image_prompt"],
                        "aspect_ratio": config.get("aspect_ratio", "9:16"),
                    },
                }
            )
        items.append(
            {
                "kind": "video",
                "shot_id": shot["id"],
                "model": video_model,
                "params": {
                    "prompt": shot.get("video_prompt") or shot.get("image_prompt"),
                    "aspect_ratio": config.get("aspect_ratio", "9:16"),
                    "duration": int(shot["duration_seconds"]),
                },
            }
        )
        audio_params = tts_payload(shot, narrator)
        if audio_params:
            items.append(
                {
                    "kind": "audio",
                    "shot_id": shot["id"],
                    "model": audio_model,
                    "params": audio_params,
                }
            )

    estimates = []
    total = 0.0
    reliable = True
    details = []
    if provider is None:
        reliable = False
        details.append("No provider is available for live cost estimation.")
    else:
        for item in items:
            if not item["model"]:
                reliable = False
                details.append(
                    f"No {item['kind']} model is configured. Discover models with "
                    "`higgsfield model list` and set project.yaml generation fields."
                )
                estimates.append({**item, "credits": None, "reliable": False})
                continue
            estimate = provider.estimate_cost(item["model"], item["params"])
            estimates.append(
                {
                    **item,
                    "credits": estimate.credits,
                    "reliable": estimate.reliable,
                    "detail": estimate.detail,
                    "source": estimate.source,
                }
            )
            if not estimate.reliable or estimate.credits is None:
                reliable = False
                details.append(estimate.detail or f"Unreliable estimate for {item['shot_id']}")
            else:
                total += float(estimate.credits)

    budget = float(config["credits"]["per_episode_budget"])
    record_estimate(
        manifest,
        estimated=total if reliable else None,
        source="provider" if provider else None,
        reliable=reliable,
        budget=budget,
    )
    manifest["generation"]["image_model"] = image_model
    manifest["generation"]["video_model"] = video_model
    manifest["generation"]["audio_model"] = audio_model
    save_manifest(episode_path, manifest)

    plan = {
        "project_id": manifest["project_id"],
        "episode_id": manifest["episode_id"],
        "state": manifest["state"],
        "budget": budget,
        "estimated_credits": total if reliable else None,
        "estimate_reliable": reliable,
        "items": estimates if estimates else items,
        "notes": details
        + [
            "MCP/CLI generations consume credits. Website Unlimited and free allowances do not apply.",
            "A local budget controller cannot stop an Agent that calls Higgsfield tools directly.",
        ],
    }
    if reliable and total > budget:
        raise BudgetError(
            f"Estimated cost {total} exceeds per-episode budget {budget}."
        )
    if not items:
        raise ValidationError("Preflight produced no generation items.")
    return plan
