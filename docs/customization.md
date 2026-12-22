---
layout: default
title: Customization
description: Copy public templates into a private series and set language, characters, narrator, and references.
---

# Customization

1. `agentic-video project create <name>`
2. Edit the copied files in `workspace/projects/<name>/`
3. Set `language` in `project.yaml` and `narrator.yaml` for that series
4. Put character reference images in `references/`
5. Use `script.example.md` and `storyboard.example.json` as starting shapes
6. Keep model IDs blank until live discovery
7. Run `agentic-video project check <name>` before production
8. Do not commit the project directory

If a required customization factor is missing, the pipeline stops. Ask the user for the missing value, update the private files, then run the check again.

You can create multiple projects. Each project has its own episodes and outputs.

Public examples stay in `templates/default-project/` and `examples/`. They use placeholder characters only.

Private series names, character identities, and brand rules belong only in `workspace/`.
