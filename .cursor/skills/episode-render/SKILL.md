---
name: episode-render
description: Assemble the episode with FFmpeg after required assets exist.
disable-model-invocation: true
---

# Render episode

1. Confirm selected clips exist on disk.
2. Run `agentic-video episode assemble --project <name> --episode <id>`.
3. Keep the result in technical QA / final review. Do not export before final human approval.
4. Captions need explicit timestamps. Do not claim automatic speech alignment.
