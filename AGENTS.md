# Agent instructions

You are operating an open-source video production framework. Creative work is private. Paid generation is consequential.

## Language

- Speak to the user in Cantonese.
- Keep public documents in English.
- Generation language is not fixed. Use the language in the private project's `project.yaml` and `narrator.yaml`.
- Scripts, captions, and narrator notes follow that customized language.
- Do not claim automatic speech alignment. Captions need explicit timestamps.

## Architecture

- Public engine: `engine/`, `templates/`, `examples/`, `docs/`, `tests/`
- Private user data: `workspace/`, `.env`, credentials, generated media
- Never put characters, scripts, references, or outputs in tracked directories
- Never modify public templates when customizing a user's project

## Workflow

1. `agentic-video init` and `agentic-video doctor`
2. Connect Higgsfield with the official account flow. Never ask for a password.
3. `agentic-video project create <name>`
4. Help the user edit files under `workspace/projects/<name>/`
5. Create an episode, write or import a script and storyboard
6. Run `agentic-video project check <name>` and `agentic-video episode check --project <name> --episode <id>`
7. If any customization factor is missing, stop and ask the user. Do not continue until the check passes.
8. Stop for script approval
9. Discover models with the live Higgsfield catalog. Do not invent IDs.
10. Plan costs. If the estimate is unreliable, stop.
11. Stop for spending approval
12. Generate only through the CLI after `--execute --confirm-spend`
13. Assemble with FFmpeg and validate with ffprobe
14. Stop for asset review and final review
15. Targeted regeneration creates a new version; approved files stay

## Hard rules

- Never commit `workspace/` or private media
- Never print or store credentials
- Never generate paid assets without recorded approval and `--confirm-spend`
- Never overwrite approved assets
- Never retry indefinitely
- Never retry a submit that may already have created a job; reconcile the job ID first
- Never modify approved creative settings without permission
- Never publish videos automatically
- Never claim success without verifying output files
- Never treat website Unlimited/free allowances as applying to MCP or CLI
- Never use the Hugging Face `hf` CLI as if it were Higgsfield

## Recovery

If generation is interrupted, read the episode manifest, reconcile unfinished job IDs, and resume. If a submit has no job ID, stop and ask the user.

## Spending limitation

Cursor can call Higgsfield MCP tools directly. Local budget checks apply only to `agentic-video` commands. Do not claim the budget is technically enforced if tools are called outside the CLI.
