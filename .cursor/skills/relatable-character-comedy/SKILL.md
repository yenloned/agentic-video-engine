---
name: relatable-character-comedy
description: Draft character-driven everyday comedy from the private project's POV, cast, and story rules. Use when writing or revising an episode script.
---

# Relatable character comedy

Use this for the writing pass. Do not hardcode one series, character, or reference creator into public engine logic.

If `project.yaml` sets `authoring.mode: external`, stop. Do not draft the episode, invent a situation, write dialogue, or revise a local script. Export `agentic-video episode export-prompt --mode NEW_EPISODE` unless the current draft began as a Claude `NEW_EPISODE` import and QA asked for a bounded revision. Leave `BLANK` for the user. Do not fill it yourself. The writing checks below belong in the exported prompt as constraints, not as a Cursor-written story.

## Load the project rules

1. Read `workspace/projects/<name>/project.yaml`, including `story_pov` when present.
2. Read `storytelling.md`, `scriptwriting-rules.md`, `characters.yaml`, `narrator.yaml`, and `creative-direction.md` if it exists.
3. If `story_pov.mode` is `fixed`, apply `story_pov.owner`. Do not choose, rotate, or override POV for the episode.
4. If POV is selectable, follow that project's storytelling file. Do not invent a narrator POV that replaces the story perspective.
5. Keep narrator voice separate from story POV. One configured narrator can still read every role.

## Before drafting

State these as writing checks, not mandatory dialogue:

1. Recognizable situation
2. POV character's angle: what they want or assume, and why the next move makes sense to them
3. Counterpart response, understood from observable words or actions
4. Escalation: the choice that changes stakes, information, or behaviour
5. Payoff: the exact line, action, or visual, and the earlier beat that earns it

## Boundaries

- Start from something the POV character notices, wants, expects, remembers, or interprets.
- The counterpart may start the incident, disagree, or get the funniest line.
- Do not cut to a counterpart-only private scene to supply a key fact the POV character could not access.
- If the counterpart reports what happened, treat that as an account, not verified truth.
- A prop insert or wider angle is allowed when it reveals no privileged information.
- Distinguish belief, audience evidence, and objective fact.
- Keep the project's language, runtime target, and branding rules.
- Silence can finish a clear joke. It cannot replace the payoff.
- Mark timing as estimated until narration is measured.
- Write `story-logic.json` with object identity, knowledge, causal claims, payoff facts, and `pov.owner` when POV is fixed.
