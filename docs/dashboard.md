---
layout: default
title: Workspace dashboard
description: Open a local read-only dashboard of the private workspace, including references, episodes, and reel-style notes.
---

# Workspace dashboard

The dashboard is a local, read-only view of the private `workspace/` tree. It shows each series, episode state, approval gates, character sheets, and reference files, including Muse reel-style notes when they exist. It also shows the pipeline guideline and the next setup steps.

`workspace/` is the live format. It is Git-ignored. Clone users who do not have a private project yet should inspect `examples/sample-project/` for the public layout. The dashboard lists that public folder when it is present, and it tells you what to run if `workspace/` or a private project does not exist yet.

## Start it

```bash
agentic-video dashboard
```

The server binds to `127.0.0.1:8765` by default and opens a browser. It does not write project files, create a workspace, approve gates, or spend credits.

```bash
agentic-video dashboard --port 8765 --no-browser
```

If `agentic-video` is not on PATH:

```bash
python -m engine dashboard --no-browser
```

## What it shows

- Private projects under `workspace/projects/`
- Language, aspect ratio, story POV, authoring mode, and model IDs
- Customization blockers from the same project check used by the CLI
- Character sheet status and any sheet images under `references/character-sheets/`
- Reference files: `references.md`, `format-reference.md`, `references/README.md`, Muse prompt, imported paste, status, and reel-style notes
- Muse reel-reference status: optional or required, listed pages, whether a prompt was exported, whether notes were imported, and the check/export/import commands. The dashboard does not log in to Instagram or Muse, and it does not export or import those files.
- Episode state, versions, shot counts, captions, and approval gates
- A file tree for the selected project, with text preview
- The pipeline guideline, from init through final approval
- Current next steps, including first-run commands when no private project exists
- An **EN** / **繁中** switch for the dashboard interface. The choice stays in the browser. CLI commands and private file contents stay in their original language.

## No project yet

If `workspace/` is missing, the dashboard tells you to run `agentic-video init` and `agentic-video doctor`. If the workspace exists but has no series, it tells you to inspect `examples/sample-project/` and run `agentic-video project create my-series`. Refresh after those commands. The dashboard itself does not create the missing folders.

## Privacy

- The dashboard reads the live private workspace on this machine.
- It binds to localhost only.
- It refuses paths outside the selected private project.
- Do not expose the port on a public interface.
- Do not copy dashboard screenshots of private characters, scripts, or references into the public repository.

The dashboard does not replace CLI checks, story QA, or human approval. Overview starts with the current next step. Open **Guide** at any time for the full sequenced pipeline, with the current step marked.
