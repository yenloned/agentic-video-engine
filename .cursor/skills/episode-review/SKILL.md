---
name: episode-review
description: Run story QA and stop for human script or asset review.
disable-model-invocation: true
---

# Episode review

1. Run `agentic-video episode qa --project <name> --episode <id>`.
2. If the verdict is `REVISE` or `BLOCK`, keep the findings. For external authoring, export `REVISE_EPISODE` only for a Claude `NEW_EPISODE` lineage. Otherwise export `NEW_EPISODE`.
3. `PASS` is not human approval.
4. Record `APPROVE`, `REJECT`, or `REQUEST_REVISION` only after the user decides.
5. Use `agentic-video episode approve` or `agentic-video episode reject`.
