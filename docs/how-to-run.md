---
layout: default
title: How to run
description: Install the engine, resume from disk, and follow the next legal production task.
---

# How to run

Use this page when someone asks how to run, start, resume, or continue the pipeline. Read this file first. Then check the live machine with the commands below. Do not answer from chat memory.

## 1. Check the local tools

From the repository root:

```bash
python -m pip install -e .
agentic-video doctor
agentic-video init
```

If `agentic-video` is not found:

```bash
python -m engine doctor
python -m engine init
```

On Windows PowerShell, use the same commands. If `python` is missing, try `py`.

`doctor` reports Python, FFmpeg, ffprobe, Git ignore rules, the private `workspace/` folder, and whether the Higgsfield CLI is installed. Higgsfield login is optional until paid generation. Website Unlimited allowances do not apply to MCP or CLI generation.

## 2. See what to do next

If a private workspace already exists:

```bash
agentic-video next
agentic-video project list
```

Then, for a known episode:

```bash
agentic-video episode next --project my-series --episode ep01
agentic-video episode status --project my-series --episode ep01
```

`next` reads `manifest.json` on disk. Follow the printed command. `episode next --execute` runs only safe automated steps such as exporting a prompt, running story QA, writing a plan, or assembling. It stops for a paste, missing customization, spending approval, and human review.

After a chat restart, run `agentic-video next` again. Do not reconstruct the workflow from memory.

## 3. First-time project setup

```bash
agentic-video project create my-series
```

Edit files only under `workspace/projects/my-series/`. Clone users can inspect `examples/sample-project/` for the public layout.

```bash
agentic-video project check my-series
agentic-video project sheets my-series check
```

If `reel_reference` is required or lists pages:

```bash
agentic-video project reel-reference my-series check
agentic-video project reel-reference my-series export-prompt
```

Stop when a check fails. Missing required character sheets are first-time generation and still need spending permission. Missing reel-style notes are a Muse handoff. Do not invent those notes.

## 4. Create or continue an episode

```bash
agentic-video episode create --project my-series --episode ep01
agentic-video episode next --project my-series --episode ep01
```

If `authoring.mode` is `external`, create placeholders only. Export a standalone Claude prompt, wait for the paste, then import it:

```bash
agentic-video episode export-prompt --project my-series --episode ep01 --mode NEW_EPISODE
agentic-video episode import-response --project my-series --episode ep01 --from-file path/to/claude-paste.json
```

The prompt starts with `BLANK: [BLANK]`. Only the user fills that field. Cursor must not write the story.

After a real draft exists:

```bash
agentic-video episode qa --project my-series --episode ep01
```

`PASS` is not human approval. Approve only after the user says so:

```bash
agentic-video episode approve --project my-series --episode ep01 --gate script
```

To request a revision:

```bash
agentic-video episode reject --project my-series --episode ep01 --gate script --decision REQUEST_REVISION --note "Shot evidence only."
```

## 5. Generate, assemble, and export

CLI generation:

```bash
agentic-video episode plan --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate preflight
agentic-video episode generate --project my-series --episode ep01
agentic-video episode generate --project my-series --episode ep01 --execute --confirm-spend
```

The generate command without `--execute --confirm-spend` is a dry run. Do not invent model IDs or prices.

Website generation uses `generation.mode: manual` in the private `project.yaml`. See [Manual production](manual-production.html).

Then:

```bash
agentic-video episode assemble --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate assets
agentic-video episode approve --project my-series --episode ep01 --gate final
agentic-video episode export --project my-series --episode ep01
```

Export only after final approval and output validation. Do not publish unless the user asks in a later step.

## 6. Cursor

Open this folder in Cursor. Ask in natural language, or use `/episode-new`, `/episode-resume`, `/episode-status`, `/episode-review`, `/episode-render`, and `/episode-retry`. Those skills still call the same CLI. Natural language is not an automatic interceptor.

To watch the private workspace, including whether local tools, Higgsfield, Muse, and series gates are ready:

```bash
agentic-video dashboard
```

Refresh the dashboard after `agentic-video doctor`. The board does not collect passwords or spend credits. Record Other Models usage there, or with `agentic-video cursor-usage --percent <n>`, after you read the consumed share in Cursor Settings.

## 7. Tests

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Tests must not make paid API calls.

## Related pages

- [Getting started](getting-started.html)
- [External authoring](external-authoring.html)
- [Manual production](manual-production.html)
- [Troubleshooting](troubleshooting.html)
