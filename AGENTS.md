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
- Public layout example: `examples/sample-project/`. `workspace/` is Git-ignored, so clone users inspect that folder for the standard private structure
- Use `agentic-video dashboard` to show the live private workspace, including connection readiness, references, Muse reel-reference status, and the setup guideline. If no private project exists, the dashboard shows the first-run steps. The dashboard stays on localhost. It never asks for a password. Official Muse, Claude, and Instagram logins stay in those sites.
- Never put characters, scripts, references, or outputs in tracked directories
- Never modify public templates when customizing a user's project
- Never copy a private series into `examples/` or other tracked paths

## How to run

If the user asks how to run, start, resume, or continue, read `docs/how-to-run.md`. Then run `agentic-video doctor` and, when a workspace exists, `agentic-video next`. Answer from those results. Do not reconstruct the workflow from chat memory.

## Workflow

1. `agentic-video init` and `agentic-video doctor`
2. Connect Higgsfield with the official account flow. Never ask for a password.
3. `agentic-video project create <name>`
4. Help the user edit files under `workspace/projects/<name>/`. Point clone users to `examples/sample-project/` for the public layout. Required sheets live in `references/character-sheets/<character-id>/`.
5. Load the private project's `project.yaml` `story_pov`, `storytelling.md`, and `creative-direction.md` when present. If POV is fixed, apply the configured owner. Do not choose a POV per episode. If `reel_reference` is required or lists pages, run `agentic-video project reel-reference <name> check`. If notes are missing, export the Muse prompt, wait for the user's paste, and import it. Cursor must not invent Instagram observations or ask for an Instagram password. See `docs/muse-reel-reference.md`.
6. Load `project.yaml` `authoring`. If mode is `external`, Cursor must not choose a topic, write script lines, seed a plot, or fill the prompt `BLANK`. Export a standalone Claude prompt, then import the JSON response. A new or non-Claude draft uses `NEW_EPISODE`. The user may fill `BLANK` with a story or topic for Claude to use.
7. Create an episode. If authoring is internal, write or import a script and storyboard. If authoring is external, create placeholders only and import Claude's JSON response. Do not attach a Cursor-written script.
8. Before any third-party Cursor model write, review, retry, or revision, check Other Models usage. Keep the 50% gate when reliable usage is available. If usage is UNKNOWN, ask once per episode for a bounded Cursor batch or a manual Claude handoff. Never treat UNKNOWN as below 50%. The batch call limit is not a token or spending cap. Do not scrape usage pages or ask for credentials. Local prompt export and JSON validation make zero model calls.
9. If authoring is internal and the agent will not write the draft itself, give one complete standalone Claude prompt with the standard DRAFT output format. Do not hand the task back with only questions.
10. Run `agentic-video project check <name>` and `agentic-video episode check --project <name> --episode <id>`
11. If any customization factor is missing, stop and ask the user. Do not continue until the check passes. Check sheets with `agentic-video project sheets <name> check`. A missing required character sheet is first-time generation: estimate, ask permission, generate with `--execute --confirm-spend`, then stop for approval or regeneration. Missing sheets do not replace the writing handoff prompt. If reel-style notes are required, check them with `agentic-video project reel-reference <name> check`. Missing notes are a Muse handoff, not a Cursor-written style summary.
12. Run `agentic-video episode qa --project <name> --episode <id>`. If the verdict is REVISE or BLOCK, revise and run QA again. PASS is not human approval. Recheck POV after storyboard or narration changes. For external authoring, export `REVISE_EPISODE` only for a Claude `NEW_EPISODE` lineage. Otherwise export `NEW_EPISODE`. Do not rewrite the draft in Cursor or give Claude replacement dialogue.
13. Stop for script approval
14. Discover models with the live Higgsfield catalog. Do not invent IDs.
15. Plan costs. If the estimate is unreliable, stop.
16. Stop for spending approval
17. Generate only through the CLI after `--execute --confirm-spend`. If `generation.mode` is `manual`, export website prompts and import the downloaded files instead.
18. Assemble with FFmpeg and validate with ffprobe
19. Stop for asset review and final review
20. Targeted regeneration creates a new version; approved files stay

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

If generation is interrupted, read the episode manifest, reconcile unfinished job IDs, and resume. Run `agentic-video episode next` to recover the next legal task from disk. If a submit has no job ID, stop and ask the user.

## Spending limitation

Cursor can call Higgsfield MCP tools directly. Local budget checks apply only to `agentic-video` commands. Do not claim the budget is technically enforced if tools are called outside the CLI.
