---
layout: default
title: Agentic Video Engine
description: Open-source AI video engine for Cursor. Approve the story and spending, generate with Higgsfield, and assemble MP4s with FFmpeg.
---

# Agentic Video Engine

Open-source AI video engine for Cursor. You approve the story and the spending. The engine assembles the final MP4 with FFmpeg.

Creative projects stay in a private `workspace/` folder. They are not uploaded to GitHub. The public layout example is `examples/sample-project/`.

## What it does

- Runs an agent-driven video pipeline from a local CLI
- Keeps characters, scripts, and generated media private
- Checks customization before planning or generation
- Stops for script, spending, asset, and final approval
- Assembles approved clips, narration, and timestamped captions with FFmpeg

## Quick start

```bash
git clone https://github.com/yenloned/agentic-video-engine.git
cd agentic-video-engine
python -m pip install -e .
agentic-video doctor
agentic-video init
```

Read the full [how to run guide](how-to-run.html). If a private workspace already exists, start with `agentic-video doctor` and `agentic-video next`.

## Documentation

- [How to run](how-to-run.html)
- [Getting started](getting-started.html)
- [Customization](customization.html)
- [Architecture](architecture.html)
- [Muse reel reference](muse-reel-reference.html)
- [Workspace dashboard](dashboard.html)
- [Story QA](story-qa.html)
- [Manual production](manual-production.html)
- [External authoring](external-authoring.html)
- [Sample project layout](https://github.com/yenloned/agentic-video-engine/tree/main/examples/sample-project)
- [Higgsfield setup](higgsfield-integration.html)
- [Troubleshooting](troubleshooting.html)
- [GitHub repository](https://github.com/yenloned/agentic-video-engine)
- [Contributing](https://github.com/yenloned/agentic-video-engine/blob/main/CONTRIBUTING.md)

## Who it is for

Developers and creators who want Cursor or another coding agent to help produce videos, while keeping creative files private and paid generation under explicit approval.

Language is not fixed. Each private project sets its own generation language.
