# Agentic Video Engine

Open-source AI video engine for Cursor. You approve the story and the spending. Higgsfield generates the shots. FFmpeg assembles the final MP4.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![GitHub](https://img.shields.io/badge/GitHub-yenloned%2Fagentic--video--engine-181717?logo=github)](https://github.com/yenloned/agentic-video-engine)

Your characters, scripts, and generated files stay in a private `workspace/` folder. They are not uploaded to GitHub. After you clone the repository, inspect `examples/sample-project/` for the standard private layout.

This project is for people who want an agent-driven video pipeline: Cursor or another coding agent runs the CLI, private series files stay local, and paid generation waits for approval.

## What you need

- Cursor
- Python 3.11 or newer
- FFmpeg and ffprobe
- A Higgsfield account with credits, when you are ready to generate

You do not need to log in to Higgsfield just to install or try the local tools. Instagram reel references, when used, go through Meta Muse and stay in the private project.

Automated generation uses Higgsfield credits. Website free or unlimited allowances do not apply.

## How to run

The short runbook is [docs/how-to-run.md](docs/how-to-run.md). If a private workspace already exists, start with `agentic-video doctor` and `agentic-video next`.

### 1. Install

```bash
git clone https://github.com/yenloned/agentic-video-engine.git
cd agentic-video-engine
python -m pip install -e .
```

On Windows PowerShell, use the same commands. If `python` is not found, try `py -m pip install -e .`.

### 2. Check the local tools

```bash
agentic-video doctor
agentic-video init
```

`doctor` checks Python, FFmpeg, and Git ignore rules. `init` creates the private `workspace/` folder.

If `agentic-video` is not found, run:

```bash
python -m engine init
```

### 3. Open the project in Cursor

Open this folder in Cursor. You can ask the Agent to run the steps below, or type the commands yourself.

### 4. Create a private series

```bash
agentic-video project create my-series
```

This copies the public templates into:

```text
workspace/projects/my-series/
```

`workspace/` is Git-ignored, so a committed `workspace-example/` folder would not survive in the public repository. The standard layout is published in `examples/sample-project/` instead. That folder uses placeholder characters only.

To view the live private workspace, including references and the setup guideline:

```bash
agentic-video dashboard
```

The dashboard binds to localhost. It shows whether local tools, Higgsfield, Muse, and series gates are ready, plus Muse reel-reference status when a series is open. You can record Other Models usage and finish official Muse, Claude, and Instagram handoffs there. It never asks for a password. If no private project exists yet, it shows the first-run steps. See [docs/dashboard.md](docs/dashboard.md).

```text
my-series/
  project.yaml
  characters.yaml
  character-bible.md
  art-style.md
  storytelling.md
  narrator.yaml
  narrator-bible.md
  scriptwriting-rules.md
  quality-checklist.md
  production-guidelines.md
  branding.md
  script.example.md
  storyboard.example.json
  references/
    README.md
    character-sheets/
  episodes/
  outputs/
```

Edit these files:

- `project.yaml` — language, models, budget, output size, optional `story_pov`
- `characters.yaml` — characters
- `character-bible.md` — names, relationships, and visual locks
- `art-style.md` — visual style
- `storytelling.md` — story rules
- `narrator.yaml` — narrator language, style, and voice
- `narrator-bible.md` — narrator notes
- `scriptwriting-rules.md` — writing rules for this series
- `quality-checklist.md` — review checks
- `production-guidelines.md` — production rules
- `branding.md` — series branding
- `references/` — source images and approved sheets in `character-sheets/<character-id>/`
- `references/reel-style.md` — optional Muse notes for Instagram reel style

Set `language` in both `project.yaml` and `narrator.yaml`. The engine uses that language. It does not assume Cantonese.

A series may set external authoring in `project.yaml`:

```yaml
authoring:
  mode: external
  writer: claude
```

Cursor then exports a standalone Claude prompt and imports the JSON response. It does not write the story, invent dialogue, or revise a local draft. The prompt starts with an optional `BLANK` field. If the user fills it, Claude uses that story or topic. If it stays `[BLANK]`, Claude invents a new episode unless the current draft began as a Claude `NEW_EPISODE` import. See the external authoring guide in `docs/external-authoring.md`.

A series may set a fixed story POV in `project.yaml`:

```yaml
story_pov:
  mode: fixed
  owner: lead-character-id
```

`owner` must be a character id from that project's `characters.yaml`. Other projects can leave POV selectable. Narrator voice stays a separate setting.

### 5. Create an episode

For internal authoring, write a real script and storyboard first. You can start from `script.example.md` and `storyboard.example.json`. External-authoring projects create placeholders and import Claude's JSON instead.

```bash
agentic-video episode create --project my-series --episode ep01 --script path/to/script.md --storyboard path/to/storyboard.json
```

If you omit `--script` and `--storyboard`, the episode is created with placeholders. Those placeholders cannot be generated.

If you want another model to write or review the script, check Cursor Other Models usage first:

```bash
agentic-video cursor-usage
agentic-video cursor-usage --percent 12.5
agentic-video episode delegate --project my-series --episode ep01 --task revise --model named-model --estimate-percent 2
```

`--percent` records the Other Models consumed share you read in Cursor Settings. Individual accounts have no public usage API.

If reliable usage is over 50%, or the next call may cross 50%, the command pauses and asks:

- A. Let Cursor run this step using the named model.
- B. Do it manually in Claude. Give me the complete copy-paste prompt.

If usage is UNKNOWN, it asks once per episode:

- A. Authorize a bounded Cursor batch with one Claude draft, one GPT review, and at most one Claude revision plus one GPT re-review.
- B. Stop and give me the complete standalone Claude prompt, then resume validation and review when I paste back the result.

UNKNOWN is not below 50%. The batch call limit is not a token or spending cap.

Choice B writes a private prompt and sets the episode to `AWAITING_MANUAL_INPUT`. Paste Claude's complete response back, then resume:

```bash
agentic-video episode resume --project my-series --episode ep01 --from-file path/to/pasted-draft.txt
```

A pasted draft still needs independent review and tests. It is not approved.

If the agent is not writing the draft, it must still give that complete Claude prompt. Stopping with only questions is not a handoff.

### 6. Check customization before any run

If the series should follow Instagram reel style from named pages, set `reel_reference` in the private `project.yaml`. Export a Meta Muse prompt, connect Instagram in Muse with the official account flow, then import the style notes. See [docs/muse-reel-reference.md](docs/muse-reel-reference.md). Do not paste an Instagram or Muse password into chat.

```bash
agentic-video project reel-reference my-series check
agentic-video project reel-reference my-series export-prompt
```

Then check customization:

```bash
agentic-video project check my-series
agentic-video project sheets my-series check
agentic-video episode check --project my-series --episode ep01
agentic-video episode qa --project my-series --episode ep01
```

If the check fails, stop. Fill in the missing items, then run the check again. Do not plan or generate until it passes.

`episode qa` reviews story logic, continuity, and comedy. `BLOCK` or `REVISE` stops approval. `PASS` is not human approval.

The check looks at language, characters, art style, storytelling, narrator, script, storyboard, captions, models, required character sheets, and required reel-style notes.

If a required character sheet is missing, treat it as first-time generation. Discover live image models after Higgsfield is connected, estimate the cost, stop for spending permission, generate with Higgsfield, save the sheet under `references/character-sheets/<character-id>/`, then stop for approval or a regeneration with feedback. Approved sheets stay in place. A regeneration writes a new version.

If required reel-style notes are missing, export the Muse prompt, wait for the paste, import it, then check again. Those notes are technique references. They are not a script and not approval.

### 7. Approve the script

```bash
agentic-video episode approve --project my-series --episode ep01 --gate script
```

### 8. Connect Higgsfield when you are ready to generate

In Cursor: **Customize → Marketplace → Higgsfield → Add**, then sign in with your own account.

Optional CLI:

```bash
npm install -g @higgsfield/cli
higgsfield auth login
higgsfield model list --json
```

Do not paste passwords or tokens into chat. Do not use the Hugging Face `hf` command.

Put the chosen model IDs in `workspace/projects/my-series/project.yaml`:

```yaml
generation:
  image_model: "your-image-model"
  video_model: "your-video-model"
  audio_model: "your-audio-model"
```

Also set `voice_id` in `narrator.yaml`.

If character sheets are still missing, generate them before shot production:

```bash
agentic-video project sheets my-series plan
agentic-video project sheets my-series approve-spend
agentic-video project sheets my-series generate --execute --confirm-spend
agentic-video project sheets my-series approve --character courier
```

Without `--execute --confirm-spend`, sheet generation is a dry run.

### 9. Estimate cost, approve spending, then generate

```bash
agentic-video episode check --project my-series --episode ep01
agentic-video episode plan --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate preflight
agentic-video episode generate --project my-series --episode ep01
```

The last command is a dry run. It does not spend credits.

When the estimate looks right:

```bash
agentic-video episode generate --project my-series --episode ep01 --execute --confirm-spend
```

### 10. Review, assemble, and export

```bash
agentic-video episode assemble --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate assets
agentic-video episode approve --project my-series --episode ep01 --gate final
agentic-video episode export --project my-series --episode ep01
```

The final MP4 is written under the private project `outputs/` folder.

If one shot is wrong:

```bash
agentic-video episode regenerate --project my-series --episode ep01 --shot shot-001
```

Only that shot is regenerated. Approved files are kept. Spending must be approved again before the new generation.

### 11. Check status at any time

```bash
agentic-video project list
agentic-video episode status --project my-series --episode ep01
```

If a chat is interrupted, resume from disk:

```bash
agentic-video episode next --project my-series --episode ep01
```

For Higgsfield website generation, set `generation.mode: manual`, plan the episode, approve spending, then import each downloaded file with `episode import-asset`. See [docs/manual-production.md](docs/manual-production.md).

## Language

The Agent can talk with you in Cantonese. Public documents stay in English.

Video language comes from your private project files, not from the chat language.

Captions need start and end times. This project does not auto-align speech yet.

## Privacy

- Private work lives in `workspace/`
- Do not commit `workspace/`, `.env`, or credentials
- Clone users can read the public layout in `examples/sample-project/`
- The engine never publishes videos by itself

## Contributing

This repository is open source. Anyone can fork it and open a public pull request.

1. Fork the repository
2. Create a branch
3. Open a pull request against `main`

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## More detail

- [Project site](https://yenloned.github.io/agentic-video-engine/)
- [How to run](docs/how-to-run.md)
- [Getting started](docs/getting-started.md)
- [Customization](docs/customization.md)
- [Architecture](docs/architecture.md)
- [Story QA](docs/story-qa.md)
- [Sample project layout](examples/sample-project/README.md)
- [Sample script](examples/sample-script.md)
- [Sample storyboard](examples/sample-storyboard.json)
- [Higgsfield setup](docs/higgsfield-integration.md)
- [Muse reel reference](docs/muse-reel-reference.md)
- [Workspace dashboard](docs/dashboard.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Contributing](CONTRIBUTING.md)

## License

MIT
