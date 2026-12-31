---
layout: default
title: Muse reel reference
description: Use Meta Muse and a personal Instagram account as a private reel-style reference before writing or planning an episode.
---

# Muse reel reference

This pipeline can take Instagram reel style from pages you name, then use those notes while writing and planning. Meta Muse is the reference step. The engine does not log in to Instagram or Muse, and it does not publish.

There is no official Muse plugin in this repository. Muse runs in the Muse app or at [muse.ai](https://muse.ai). Connect Instagram there with the official account flow. Do not paste an Instagram or Muse password into Cursor chat, project files, or the CLI.

## What Muse does in this pipeline

1. You name one or more public Instagram pages, or your own connected account.
2. The CLI writes a standalone Muse prompt under the private project.
3. You paste that prompt into Muse. Muse reads what its Instagram connector can see and returns style notes.
4. The CLI imports those notes into the private project.
5. Later writing prompts include the imported notes as technique references.
6. Episode scripts still follow the project's authoring mode. Muse notes are not a script and are not approval.

Borrow pacing, shot grammar, hooks, caption density, and production needs. Do not copy another creator's plots, lines, catchphrases, faces, voices, branding, or designs.

## Enable it in a private project

Edit `workspace/projects/<name>/project.yaml`:

```yaml
reel_reference:
  required: true
  source: muse
  pages:
    - handle: example.page
      url: https://www.instagram.com/example.page/
```

- `required: true` makes project and episode checks stop until imported notes exist.
- `pages` can list one handle or several. The check also stops when pages are listed and notes are still missing.
- Leave the block out, or set `required: false` with no pages, when a series does not use reel references.
- Keep real handles only in the private project. Public examples use placeholder names.

Clone users can inspect `examples/sample-project/` for the public layout, including the placeholder `references/reel-style.md`.

## Commands

```bash
agentic-video project reel-reference my-series check
agentic-video project reel-reference my-series export-prompt
agentic-video project reel-reference my-series import --from-file path/to/muse-paste.md
```

You can also pass pages on export:

```bash
agentic-video project reel-reference my-series export-prompt --page example.page --page another.page
```

`export-prompt` writes `references/muse-reel-prompt.md` and records `AWAITING_MANUAL_INPUT`. Paste the prompt into a fresh Muse chat. Save Muse's complete reply to a private file, then import it.

`agentic-video dashboard` shows whether reel references are optional or required, the listed pages, prompt and import files, and the same check/export/import commands. The Muse card opens `https://muse.ai/`, then lets you confirm the official login and paste the reply. The dashboard does not log in to Muse or Instagram and never asks for a password.

A successful import writes:

- `references/reel-style.md` — canonical style notes
- `references/reel-reference-import.md` — the raw Muse paste
- `references/reel-reference-status.json` — import status
- `format-reference.md` — only when that file is missing or was created by an earlier import

These files stay in `workspace/`. They are Git-ignored with the rest of the private project.

## Muse and Instagram limits

- Instagram connects inside Muse, often automatically when the Instagram account is in the same Accounts Center as the Meta account used for Muse.
- A personal account can expose posts. Reach and insights need a professional account.
- Other people's pages expose public material only. Per-post views, reach, saves, and shares for another account should be treated as unavailable unless Muse actually returned them.
- Muse may summarize captions, comments, and visible structure. It may not watch every reel frame. Treat missing video detail as missing. Do not invent it.
- Connector features roll out by account and region. Trust what the connected Muse account can actually open.
- This engine never claims that a Muse or Instagram connection succeeded unless the imported files exist.

## After the notes are imported

Run the usual checks:

```bash
agentic-video project check my-series
agentic-video episode check --project my-series --episode ep01
```

If `authoring.mode` is `external`, Cursor still must not choose a topic or write script lines. The Claude prompt can include the imported style notes as techniques. Claude still invents the episode.

If authoring is internal, the writer uses the same notes and still produces an original script.

`PASS` on later story QA is not human approval. Paid generation still waits for spending approval.

## What this step does not do

- It does not install or require a Cursor Marketplace Muse plugin.
- It does not scrape Instagram from this repository.
- It does not post, schedule, or delete Instagram content.
- It does not replace character sheets, story QA, or approval gates.
