---
name: episode-status
description: Show persisted episode stage, status, and the next legal task.
disable-model-invocation: true
---

# Episode status

Run:

```bash
agentic-video episode status --project <name> --episode <id>
agentic-video episode next --project <name> --episode <id>
```

Report `state`, `stage`, `status`, pending approvals, and the next command. Do not treat chat memory as the source of truth.
