---
name: episode-new
description: Create a new private episode workspace and report the next legal production task.
disable-model-invocation: true
---

# New episode

1. Identify the private project under `workspace/projects/`.
2. Load `project.yaml`, including `authoring` and `story_pov`.
3. Create the episode with `agentic-video episode create --project <name> --episode <id>`.
4. For `authoring.mode: external`, create placeholders only. Do not attach a Cursor-written script.
5. Run `agentic-video episode next --project <name> --episode <id>`.
6. If the next task is a handoff, export the prompt and stop. Do not fill `BLANK`.
7. Never skip approval gates or paid-generation checks.
