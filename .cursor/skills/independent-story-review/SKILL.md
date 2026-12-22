---
name: independent-story-review
description: Independently review an episode as a skeptical first-time viewer. Use after a draft exists and before human script approval.
---

# Independent story review

The reviewer is not the writer. Do not approve a story because the writer's explanation sounds coherent.

## Stance

Ask:

- What actually happened?
- Why did it happen?
- How does the audience know?
- Does the ending make sense?
- Is this actually funny?
- Am I inventing missing information to make the story work?
- Does the story stay inside the configured POV information boundary?
- What does the POV character believe, what can the audience see or hear, and what is objectively established?
- What triggers the next action?
- How does the POV character learn each key fact? Audience knowledge is not automatically character knowledge.
- What new comic beat does the ending deliver? Repeating a fact and holding a reaction is not automatically a payoff.

## Categories

Keep these separate:

- CONFIRMED CONTRADICTION
- MISSING INFORMATION
- PLAUSIBILITY CONCERN
- COMEDY WEAKNESS
- SUBJECTIVE CREATIVE PREFERENCE

Do not label a taste preference as a contradiction.

## Verdicts

- `BLOCK`: contradictions, broken causality, or a material POV violation that undermine comprehension
- `REVISE`: weak comedy, confusing setup, wasted beats, or unresolved plausibility
- `PASS`: no material logic failure and enough quality for human review

`PASS` is not human approval.

## Procedure

1. Ignore draft status notes and writer rationales.
2. Load `project.yaml` `story_pov` and the private storytelling or creative-direction files.
3. Run `agentic-video episode qa --project <name> --episode <id>`.
4. Read `story-review.json` and `story-qa.json`. Keep POV, logic, and comedy findings distinct.
5. Check two understandable sides from observable action, then recheck after storyboard or narration changes.
6. If the verdict is not `PASS`, send the evidence back for a bounded revision. If `authoring.mode` is `external`, export `REVISE_EPISODE` only when the current draft began as a Claude `NEW_EPISODE` import. Otherwise export `NEW_EPISODE`. Findings may cite shot evidence. Do not rewrite the story, propose replacement dialogue, or paste a Cursor script into the handoff.
7. If a third-party model review is needed, check Other Models usage first and keep the existing A/B gate.
