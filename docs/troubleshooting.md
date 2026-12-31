---
layout: default
title: Troubleshooting
description: Fix install, FFmpeg, Higgsfield CLI, cost estimation, subtitle, and privacy issues.
---

# Troubleshooting

## How do I run this?

Read [How to run](how-to-run.html). Then:

```bash
agentic-video doctor
agentic-video next
```

Follow the printed next command. Do not reconstruct episode state from chat memory.

## `agentic-video` is not found

```bash
python -m pip install -e .
```

## FFmpeg missing

Install FFmpeg and confirm `ffmpeg -version` and `ffprobe -version`.

## Higgsfield CLI missing

Install `@higgsfield/cli`. If `hf` exists on PATH, check `hf version`. Hugging Face's `hf` is not Higgsfield.

## Authentication errors

Run `higgsfield auth login` yourself. Then:

```bash
higgsfield workspace list
higgsfield workspace set <workspace_id>
```

Do not paste the token into chat.

## Plan fails with unreliable estimate

Set real model IDs after `higgsfield model list`. If `generate cost` fails, paid generation stays blocked.

## Assembly fails on subtitles

The MVP burns timestamped SRT files with FFmpeg's `subtitles` filter. Confirm the local FFmpeg build includes libass.

## Cursor usage is UNKNOWN

`agentic-video cursor-usage` returns UNKNOWN when no supported usage snapshot is available. Individual accounts have no public usage API. Read the Other Models consumed share in Cursor Settings or at `https://cursor.com/dashboard`, then record it with `agentic-video cursor-usage --percent <n>` or the dashboard usage card. Do not scrape the Cursor dashboard or paste account tokens. UNKNOWN is not below 50%. Ask once per episode for a bounded Cursor batch or a manual Claude handoff. The batch call limit is not a token or spending cap.

## External authoring import failed

Keep the raw response in the private episode `handoff/` folder. Import keeps `last-raw-response.txt` and reports the exact field or mismatch. Export a correction prompt with `agentic-video episode export-prompt --correction`. Do not repair the story in Cursor. If project settings changed after export, export again. If candidate history changed, import rechecks the latest ledger before advancing.

## Dashboard does not start

`agentic-video dashboard` binds to localhost only. If the port is busy, pass `--port` with a free port. The dashboard reads `workspace/` and does not create private projects by itself. Refresh it to see whether Python, FFmpeg, Higgsfield, Muse notes, and series gates are ready. Higgsfield stays untested until the official CLI is installed and a read-only account check succeeds.

If the dashboard opens with no projects, follow the on-screen first-run steps: `agentic-video init`, `agentic-video doctor`, then `agentic-video project create my-series`. Inspect `examples/sample-project/` for the public layout. Refresh after the project exists.

## Looking for a workspace example

`workspace/` is Git-ignored. The public layout is `examples/sample-project/`. Create a real private project with `agentic-video project create <name>`.

## Missing character sheets

If `character_references_required` is true, run `agentic-video project sheets <name> check`. Missing sheets are first-time generation. Discover live models, estimate cost, and wait for spending permission before `--execute --confirm-spend`.

## Missing Muse reel-style notes

If `reel_reference.required` is true, or `reel_reference.pages` is not empty, run `agentic-video project reel-reference <name> check`. Export a Muse prompt, paste it into Muse, then import the reply. Do not paste an Instagram password into chat. Do not invent the style notes in Cursor. See the Muse reel reference guide.

## Muse reel-reference import failed

Keep the raw Muse paste in the private project. The importer rejects empty notes, missing required headings, leftover placeholders, and secret-looking text. Export the prompt again if the page list changed. A successful import is reference material, not script approval.

## Workspace files appear in Git

Confirm `.gitignore` contains `workspace/` and run `git check-ignore -v workspace/projects/example`. If files were already committed, stop and report it. Do not rewrite history automatically.
