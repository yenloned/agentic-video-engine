---
layout: default
title: Troubleshooting
description: Fix install, FFmpeg, Higgsfield CLI, cost estimation, subtitle, and privacy issues.
---

# Troubleshooting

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

`agentic-video cursor-usage` returns UNKNOWN when no supported usage snapshot is available. Do not scrape the Cursor dashboard or paste account tokens. UNKNOWN is not below 50%. Ask once per episode for a bounded Cursor batch or a manual Claude handoff. The batch call limit is not a token or spending cap.

## External authoring import failed

Keep the raw response in the private episode `handoff/` folder. Import keeps `last-raw-response.txt` and reports the exact field or mismatch. Export a correction prompt with `agentic-video episode export-prompt --correction`. Do not repair the story in Cursor. If project settings changed after export, export again. If candidate history changed, import rechecks the latest ledger before advancing.

## Looking for a workspace example

`workspace/` is Git-ignored. The public layout is `examples/sample-project/`. Create a real private project with `agentic-video project create <name>`.

## Missing character sheets

If `character_references_required` is true, run `agentic-video project sheets <name> check`. Missing sheets are first-time generation. Discover live models, estimate cost, and wait for spending permission before `--execute --confirm-spend`.

## Workspace files appear in Git

Confirm `.gitignore` contains `workspace/` and run `git check-ignore -v workspace/projects/example`. If files were already committed, stop and report it. Do not rewrite history automatically.
