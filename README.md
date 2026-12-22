# Agentic Video Engine

Make AI videos with Cursor. You approve the story and the spending. The engine assembles the final MP4.

Your characters, scripts, and generated files stay in a private `workspace/` folder. They are not uploaded to GitHub.

## What you need

- Cursor
- Python 3.11 or newer
- FFmpeg
- A Higgsfield account with credits, when you are ready to generate

You do not need to log in to Higgsfield just to install or try the local tools.

Automated generation uses Higgsfield credits. Website free or unlimited allowances do not apply.

## Install

```bash
git clone https://github.com/yenloned/agentic-video-engine.git
cd agentic-video-engine
python -m pip install -e .
agentic-video doctor
agentic-video init
```

## How to use

1. Open this folder in Cursor.
2. Ask the Agent to set up a private project, or run:

```bash
agentic-video project create my-series
```

3. Edit the copied files in `workspace/projects/my-series/`:
   - characters
   - art style
   - narrator
   - storytelling rules

4. Create an episode and approve the script:

```bash
agentic-video episode create --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate script
```

5. When you are ready to generate, connect Higgsfield in Cursor Marketplace and sign in with your own account. Do not paste passwords into chat.

6. Estimate cost, approve spending, then generate:

```bash
agentic-video episode plan --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate preflight
agentic-video episode generate --project my-series --episode ep01 --execute --confirm-spend
```

7. Review, assemble, and export:

```bash
agentic-video episode assemble --project my-series --episode ep01
agentic-video episode approve --project my-series --episode ep01 --gate assets
agentic-video episode approve --project my-series --episode ep01 --gate final
agentic-video episode export --project my-series --episode ep01
```

If one shot is wrong:

```bash
agentic-video episode regenerate --project my-series --episode ep01 --shot shot-001
```

Only that shot is regenerated. Approved files are kept.

## Cantonese videos

The Agent can talk with you in Cantonese. Scripts, narration, and captions can also be Cantonese.

Captions need start and end times. This project does not auto-align Cantonese speech yet.

Public documents stay in English.

## Privacy

- Private work lives in `workspace/`
- Do not commit `workspace/`, `.env`, or credentials
- The engine never publishes videos by itself

## More detail

- [Getting started](docs/getting-started.md)
- [Higgsfield setup](docs/higgsfield-integration.md)
- [Troubleshooting](docs/troubleshooting.md)

## License

MIT
