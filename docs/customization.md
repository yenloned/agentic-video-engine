---
layout: default
title: Customization
description: Copy public templates into a private series and set language, characters, narrator, and references.
---

# Customization

1. `agentic-video project create <name>`
2. Edit the copied files in `workspace/projects/<name>/`
3. Set `language` in `project.yaml` and `narrator.yaml` for that series
4. Optionally set `story_pov` in `project.yaml`. Use `mode: fixed` and `owner: <character-id>` when the series has one permanent story POV. Use `mode: selectable` when episodes may choose. Narrator voice is a separate setting.
5. Optionally set `authoring.mode: external` and `authoring.writer: claude` when Claude is the sole story writer. External export also needs `creative-direction.md` and `references.md` in the private project root. In that mode Cursor must not draft the episode or revise a local script.
6. Optionally set `reel_reference.required: true` and list Instagram pages when the series should follow reel style notes from Meta Muse. Export a Muse prompt, import the notes, and keep those files private. See the Muse reel reference guide. Cursor must not invent the style summary.
7. Customize `character-bible.md`, `narrator-bible.md`, `scriptwriting-rules.md`, `quality-checklist.md`, `production-guidelines.md`, and `branding.md`. Put the canonical POV rule in the private creative brief or `storytelling.md`.
8. If `character_references_required` is true, each character needs an approved sheet in `references/character-sheets/<character-id>/`
9. Use `script.example.md` and `storyboard.example.json` as starting shapes
10. Keep model IDs blank until live discovery
11. Run `agentic-video project check <name>` before production. If reel references are required, also run `agentic-video project reel-reference <name> check`.
12. Do not commit the project directory

If a required customization factor is missing, the pipeline stops. Ask the user for the missing value, update the private files, then run the check again.

You can create multiple projects. Each project has its own episodes and outputs.

Public examples stay in `templates/default-project/` and `examples/sample-project/`. They use placeholder characters only. `workspace/` is Git-ignored, so clone users should read `examples/sample-project/` for the standard private layout. A committed `workspace-example/` folder is not used, because that tree is ignored with the rest of `workspace/`.

Check sheets with:

```bash
agentic-video project sheets <name> check
```

Check reel-style notes with:

```bash
agentic-video project reel-reference <name> check
```

Private series names, character identities, and brand rules belong only in `workspace/`.
