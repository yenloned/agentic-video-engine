---
name: episode-resume
description: Resume an interrupted episode from persisted manifest state.
disable-model-invocation: true
---

# Resume episode

1. Read `agentic-video episode status` and `agentic-video episode next`.
2. Reconcile unfinished jobs before any new paid submit.
3. If a handoff is waiting, import the pasted file. Do not invent missing creative content.
4. Execute `--execute` only for safe automated steps such as prompt export, story QA, manual planning, or assembly.
5. Stop at approval, spending, missing customization, or missing media.
