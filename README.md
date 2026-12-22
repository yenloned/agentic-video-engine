# Agentic Video Engine

Open-source AI video engine for Cursor. You approve the story and the spending. Higgsfield generates the shots. FFmpeg assembles the final MP4.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![GitHub](https://img.shields.io/badge/GitHub-yenloned%2Fagentic--video--engine-181717?logo=github)](https://github.com/yenloned/agentic-video-engine)

Your characters, scripts, and generated files stay in a private `workspace/` folder. They are not uploaded to GitHub.

This project is for people who want an agent-driven video pipeline: Cursor or another coding agent runs the CLI, private series files stay local, and paid generation waits for approval.

## What you need

- Cursor
- Python 3.11 or newer
- FFmpeg and ffprobe
- A Higgsfield account with credits, when you are ready to generate

You do not need to log in to Higgsfield just to install or try the local tools.

Automated generation uses Higgsfield credits. Website free or unlimited allowances do not apply.

## How to run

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

Edit these files:

- `project.yaml` — language, models, budget, output size
- `characters.yaml` — characters
- `art-style.md` — visual style
- `storytelling.md` — story rules
- `narrator.yaml` — narrator language, style, and voice
- `references/` — character reference images, if the series needs them

Set `language` in both `project.yaml` and `narrator.yaml`. The engine uses that language. It does not assume Cantonese.

### 5. Create an episode

Write a real script and storyboard first. You can start from `script.example.md` and `storyboard.example.json`.

```bash
agentic-video episode create --project my-series --episode ep01 --script path/to/script.md --storyboard path/to/storyboard.json
```

If you omit `--script` and `--storyboard`, the episode is created with placeholders. Those placeholders cannot be generated.

### 6. Check customization before any run

```bash
agentic-video project check my-series
agentic-video episode check --project my-series --episode ep01
```

If the check fails, stop. Fill in the missing items, then run the check again. Do not plan or generate until it passes.

The check looks at language, characters, art style, storytelling, narrator, script, storyboard, captions, models, and required reference images.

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

## Language

The Agent can talk with you in Cantonese. Public documents stay in English.

Video language comes from your private project files, not from the chat language.

Captions need start and end times. This project does not auto-align speech yet.

## Privacy

- Private work lives in `workspace/`
- Do not commit `workspace/`, `.env`, or credentials
- The engine never publishes videos by itself

## Contributing

This repository is open source. Anyone can fork it and open a public pull request.

1. Fork the repository
2. Create a branch
3. Open a pull request against `main`

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## More detail

- [Project site](https://yenloned.github.io/agentic-video-engine/)
- [Getting started](docs/getting-started.md)
- [Customization](docs/customization.md)
- [Architecture](docs/architecture.md)
- [Sample script](examples/sample-script.md)
- [Sample storyboard](examples/sample-storyboard.json)
- [Higgsfield setup](docs/higgsfield-integration.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Contributing](CONTRIBUTING.md)

## License

MIT
