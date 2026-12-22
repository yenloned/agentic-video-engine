---
layout: default
title: Getting started
description: Install Agentic Video Engine, initialize the private workspace, and create a local project.
---

# Getting started

## 1. Install local tools

- Python 3.11+
- FFmpeg and ffprobe
- This repository

```bash
git clone https://github.com/yenloned/agentic-video-engine.git
cd agentic-video-engine
python -m pip install -e ".[dev]"
agentic-video doctor
agentic-video init
```

You can install and initialize without logging in to Higgsfield. Connect Higgsfield only when you are ready to generate.

## 2. Connect Higgsfield

Preferred: Cursor Marketplace → Higgsfield → Add → sign in.

Optional CLI:

```bash
npm install -g @higgsfield/cli
higgsfield auth login
higgsfield workspace list
higgsfield workspace set <workspace_id>
```

Do not paste tokens into chat. Do not use the Hugging Face `hf` command.

## 3. Create a private project

```bash
agentic-video project create my-series
```

Edit files under `workspace/projects/my-series/`. Those files stay local.

Then check customization:

```bash
agentic-video project check my-series
```

If the check fails, stop and complete the missing factors before continuing.

## 4. Produce an episode

```bash
agentic-video episode create --project my-series --episode ep01
agentic-video episode check --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate script
```

Discover models, set them in `project.yaml`, then:

```bash
agentic-video episode plan --project my-series --episode ep01
```

Stop and review the credit estimate before approving spending.
