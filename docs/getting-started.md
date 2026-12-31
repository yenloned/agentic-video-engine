---
layout: default
title: Getting started
description: Install Agentic Video Engine, initialize the private workspace, and create a local project.
---

# Getting started

If you only need the current run commands, read [How to run](how-to-run.html) first. After a workspace exists, run `agentic-video doctor` and `agentic-video next`.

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

To see the live workspace, including connection readiness, references, Muse reel-reference status, and the setup guideline, run `agentic-video dashboard`. If no private project exists yet, the dashboard shows the first-run steps. It stays on localhost and never asks for a password. See [Workspace dashboard](dashboard.html).

`workspace/` is Git-ignored. Clone users should inspect `examples/sample-project/` for the standard private layout, including `character-bible.md`, narrator notes, writing rules, and `references/character-sheets/`.

Then check customization:

```bash
agentic-video project check my-series
agentic-video project sheets my-series check
```

If the series uses Instagram reel style as a reference, set `reel_reference` in the private `project.yaml`, then:

```bash
agentic-video project reel-reference my-series check
agentic-video project reel-reference my-series export-prompt
```

Paste the exported prompt into Meta Muse. Connect Instagram in Muse with the official account flow. Import Muse's style notes before writing or planning. See [Muse reel reference](muse-reel-reference.html). The engine does not log in to Instagram or Muse, and it does not ask for those passwords.

If the check fails, stop and complete the missing factors before continuing. A missing required character sheet is first-time generation: discover models after Higgsfield is connected, estimate cost, ask for spending permission, generate, then stop for approval or regeneration. A missing required reel-style note is a Muse handoff: export the prompt, wait for the paste, import it, then check again.

## 4. Produce an episode

```bash
agentic-video episode create --project my-series --episode ep01
agentic-video episode check --project my-series --episode ep01
agentic-video episode qa --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate script
```

If required reel-style notes are missing, `episode check` prints a Muse prompt first and waits for the imported notes. If the script is still a placeholder after that, `episode check` prints a complete Claude prompt. Internal-authoring projects use the DRAFT format. External-authoring projects export a standalone JSON-contract prompt. Write the draft only when the project allows internal authoring. Otherwise paste the prompt into Claude and import the JSON response. Do not stop with only questions.

If `authoring.mode` is `external`, Cursor must not write the story or hand Claude a local draft. `episode check` and `episode qa` require a Claude `NEW_EPISODE` import before revision or approval. Save the pasted JSON as `handoff/claude-paste.json`, not as an unimported `*-response.json` file. The exported prompt starts with `BLANK: [BLANK]`. Fill it only when you want Claude to use that story or topic.

After a real draft exists, `episode qa` must return `PASS` before script approval. `PASS` is not human approval. If the private project sets a fixed story POV, the writer and reviewer apply that owner instead of choosing a POV per episode.

To write or review with another model, run `agentic-video cursor-usage` and `agentic-video episode delegate` first. If usage is UNKNOWN, read the Other Models consumed share in Cursor Settings and record it with `agentic-video cursor-usage --percent <n>` or the dashboard. If reliable usage crosses the 50% gate, choose A or B for that named step. If usage stays UNKNOWN, authorize one bounded episode batch or take the manual Claude prompt. A pasted Claude draft is not approval.

Discover models, set them in `project.yaml`, then:

```bash
agentic-video episode plan --project my-series --episode ep01
```

Stop and review the credit estimate before approving spending.

If the shots will be generated on the Higgsfield website, set `generation.mode: manual` and follow [Manual production](manual-production.html). After any interruption, run `agentic-video episode next --project my-series --episode ep01`.
