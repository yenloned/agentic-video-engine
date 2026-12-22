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

## Workspace files appear in Git

Confirm `.gitignore` contains `workspace/` and run `git check-ignore -v workspace/projects/example`. If files were already committed, stop and report it. Do not rewrite history automatically.
