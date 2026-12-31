---
name: episode-retry
description: Retry a failed or rejected shot without overwriting approved assets.
disable-model-invocation: true
---

# Retry a shot

1. Read the manifest and stored job IDs first.
2. If a submit may already have created a job, reconcile that job. Do not resubmit blindly.
3. For CLI generation, use `agentic-video episode regenerate --shot <id>` and wait for spending approval.
4. For `generation.mode: manual`, import a new file with `--new-attempt`. Previous versions stay on disk.
5. Never overwrite an approved asset.
