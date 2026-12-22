---
name: story-logic-validator
description: Validate causality, object continuity, space, knowledge, timeline, and payoff support. Use when writing, revising, or checking an episode story.
---

# Story logic validator

Use this before comedy review and before asking for human approval.

## Procedure

1. Read the episode `script.md` and `storyboard.json`.
2. If `authoring.mode` is `external` and the current draft is not a Claude `NEW_EPISODE` import, export `NEW_EPISODE`. Do not repair a local draft. If the draft is a Claude import and the packet is missing or incomplete, export a Claude revision prompt. Do not invent packet facts. Otherwise write or update `story-logic.json` with:
   - objects: id, kind, owner, location, state, properties, whether the audience is shown the identity
   - characters: location and known facts
   - events in shot order, including transitions and knowledge gained
   - causal claims that name the shot where the effect is visible
   - payoff.depends_on facts the ending uses
3. Run `agentic-video episode qa --project <name> --episode <id>`.
4. If the verdict is `REVISE` or `BLOCK`, keep the listed findings. For internal authoring, fix only those findings. For external authoring, export `REVISE_EPISODE` only for a Claude `NEW_EPISODE` lineage; otherwise export `NEW_EPISODE`. Findings cite evidence only. Do not invent identities, dialogue, or a replacement plot.
5. Keep the packet generic. Do not add keyword detectors for one series, character, or prop. If `story-logic.json` is missing, QA cannot `PASS`.

## Required checks

- Causality: important events have causes, and claimed effects are visible.
- Object continuity: identity, owner, location, state, and transitions.
- Spatial continuity: movement, doors, and whether an object is reachable.
- Character knowledge: nobody uses a fact they never received.
- Timeline: events stay in a plausible order.
- Setup and payoff: the ending uses established information.
- Audience comprehension: a first-time viewer can follow the story from the shots.

Intentional absurdity is allowed only when `intentional_absurdity` is true and the comic rule is shown first.
