---
name: comedy-review
description: Review comic premise, escalation, punchline, pacing, and whether silence actually pays off. Use after story logic QA and before human approval.
---

# Comedy review

Comedy review is separate from technical validation and from story-logic checks.

## Procedure

1. Read the private project's storytelling, narrator, and script rules. Do not hardcode one series into the public engine.
2. Read only the shots and spoken lines. Do not treat writer notes as audience information.
3. Run `agentic-video episode qa --project <name> --episode <id>` and read the comedy findings.
4. If comedy is `REVISE`, return specific shot evidence. If `authoring.mode` is `external`, export `REVISE_EPISODE` only for a Claude `NEW_EPISODE` lineage; otherwise export `NEW_EPISODE`. Do not write a replacement joke, dialogue, or premise.

## Questions

1. Is there a clear comic premise?
2. Does the setup establish an expectation?
3. Does the story escalate or change the situation?
4. Is the punchline understandable?
5. Is the payoff surprising or amusing?
6. Does the joke depend on unexplained information?
7. Is the humour natural rather than forced?
8. Does the story waste time before the joke?
9. Does the joke work without the narrator explaining it?
10. Does the ending justify the runtime?

Deadpan delivery is allowed. A silent reaction only works after the shots have already created a comic situation. Silence cannot replace a missing punchline.

Keep comedy findings separate from POV and story-logic findings. A joke that needs a hidden scene or a narrator explanation of someone else's private thoughts is not a successful payoff.

Project language, narrator count, runtime, and branding rules come from the private project files.
