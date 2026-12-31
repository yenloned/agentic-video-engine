---
layout: default
title: Manual production
description: Resume from persisted state, generate on the Higgsfield website, and import local media.
---

# Manual production

The engine keeps episode progress in `manifest.json`. After a chat restart, run:

```bash
agentic-video next
agentic-video episode next --project my-series --episode ep01
```

`episode next --execute` performs only safe automated steps, such as exporting a prompt, running story QA, writing a plan, or assembling. It stops for human handoffs, missing customization, spending approval, and final review.

## Website generation

Set this in the private `project.yaml` when shots will be generated on the Higgsfield website:

```yaml
generation:
  mode: manual
```

Then, after script approval:

```bash
agentic-video episode plan --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate preflight
```

The plan writes one prompt per shot under `episodes/<id>/handoff/manual/`. Website cost stays `UNKNOWN` until you accept spending. Import each downloaded file:

```bash
agentic-video episode import-asset --project my-series --episode ep01 --shot shot-001 --kind video --from-file path/to/clip.mp4
```

A rejected shot keeps the previous file. Import the replacement with `--new-attempt`.

CLI generation still needs a live model list, a reliable credit estimate, and `--execute --confirm-spend`. Do not invent model IDs or prices.

## Review decisions

```bash
agentic-video episode reject --project my-series --episode ep01 --gate script --decision REQUEST_REVISION --note "Shot 3 never shows the key fact."
```

`PASS` from story QA is not human approval. The episode cannot complete before `--gate final`.
