---
layout: default
title: Architecture
description: Public production engine and private creative workspace for the Agentic Video Engine.
---

# Architecture

The repository has two layers.

## Layer A: public production engine

`engine/` contains provider adapters, preflight, generation, approvals, credits, assets, state, FFmpeg assembly, and validation. It has no hardcoded creative identities.

## Layer B: private customization

`workspace/projects/<name>/` holds characters, art style, narrator settings, scripts, storyboards, generated media, and manifests.

The engine reads those files. Users do not need to edit engine source to change a series.

`workspace/` is created at runtime and ignored by Git. The public layout example is `examples/sample-project/`.

## Persistence

Episode state lives in `manifest.json` on disk. Chat memory is not authoritative. The manifest keeps the existing `state` machine and also stores derived `stage` and `status` fields. `agentic-video episode next` reads that file and returns the next legal task.

`generation.mode: manual` exports Higgsfield website prompts and imports local media. CLI generation remains the paid automated path.

## Character sheets

If a project requires character references, the engine checks `references/character-sheets/<character-id>/`. A missing sheet is first-time generation: estimate cost, ask for permission, generate with Higgsfield, save a new version in the private project, then stop for approval or a regeneration. Use `agentic-video project sheets <name>`. Approved sheets stay in place.

## Muse reel reference

If a project requires Instagram reel style notes, or lists reference pages, the engine checks `references/reel-style.md`. Missing notes are a Muse handoff: export a standalone prompt, let the user run it in Muse, import the paste, then stop for review of those notes. The engine does not log in to Instagram or Muse. Imported notes are technique references for later writing. They are not a script and not approval. See [Muse reel reference](muse-reel-reference.html).

## Story QA

After a draft exists, `agentic-video episode qa` checks story logic, continuity, comedy, story POV, and timing labels. If `project.yaml` sets `story_pov.mode: fixed`, the workflow applies `story_pov.owner` and does not choose a POV per episode. Script approval and production stay blocked unless QA returns `PASS` and a human still approves the script. See [Story QA](story-qa.html).

## Third-party model gate

Writing or reviewing a script with a third-party Cursor model is gated on the Other Models usage pool. If reliable usage is over 50% or may cross 50%, the engine pauses. If usage is UNKNOWN, it asks once per episode for a bounded Cursor batch or a manual Claude handoff. UNKNOWN is not below 50%. The batch call limit is not a token or spending cap. Manual Claude handoff stores `AWAITING_MANUAL_INPUT` and a private prompt. If `episode check` finds a placeholder script or storyboard, it prints that complete prompt. Internal-authoring projects use the DRAFT format. If `project.yaml` sets `authoring.mode: external`, Cursor exports a self-contained Claude prompt and later imports a JSON response. Cursor does not write the story, invent script lines, or revise a local draft in that mode. A new episode, and any draft that did not begin as a Claude `NEW_EPISODE` import, uses `NEW_EPISODE`. `REVISE_EPISODE` is only for that Claude lineage. A returned draft is validated, versioned, and still needs review and tests before human approval. See [External authoring](external-authoring.html).

## Providers

The MVP implements Higgsfield only. Other providers can be added behind `GenerationProvider` later.

## Workspace dashboard

`agentic-video dashboard` serves a local view of `workspace/`. It shows a connections and readiness board, plus projects, episodes, character sheets, reference files, Muse reel-reference status, and the pipeline guideline. If no private project exists, it shows the first-run steps. It does not create the workspace, collect passwords, log in to Muse, Instagram, Claude, or Higgsfield, approve work, or spend credits. Official account login stays in the other site. See [Workspace dashboard](dashboard.html).

## Privacy

`workspace/` is created at runtime and ignored by Git. Public templates in `templates/` are copied, never customized in place. Public examples in `examples/` stay generic.
