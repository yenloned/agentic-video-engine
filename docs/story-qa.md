---
layout: default
title: Story QA
description: Logic, comedy, continuity, and approval gates that run before human script approval.
---

# Story QA

Technical storyboard checks only prove that a file is well formed. They do not prove that a story is coherent or funny.

After a draft exists, run:

```bash
agentic-video episode qa --project my-series --episode ep01
```

The command writes private `story-qa.json` and `story-review.json` files in the episode folder.

## Stages

1. Story concept
2. Narrative logic review
3. Comedy quality review
4. Shot and continuity review
5. Narration and timing review
6. Human approval
7. Production

A `BLOCK` or `REVISE` verdict stops script approval and production. A `PASS` verdict only means the draft can go to human review.

## What is checked automatically

The engine can check structured state:

- object identity and transitions
- spatial movement
- character knowledge
- causal claims that name a demonstrating shot
- payoff facts
- story POV policy from `project.yaml` `story_pov`, including episode overrides of a fixed owner
- action triggers, character knowledge paths, and whether the ending adds a new beat
- workflow gates

The engine checks the writer-supplied `story-logic.json` packet and whether that packet covers every storyboard shot. It does not reverse-engineer one plot from keywords, and it does not invent missing object identities. POV checks use structured packet and storyboard fields such as `pov.owner`, `scene_access`, and `narrated_private_thoughts`. A keyword scan cannot judge POV or comedy.

Deterministic code cannot understand every joke or every contradiction. Semantic review still needs an independent reviewer, and humour still needs a human. Public QA rules stay generic. They are not tuned to one episode, character, or prop.

## Continuity packet

Each episode should include `story-logic.json`. The packet records objects, events, knowledge, causal claims, and the facts the payoff depends on.

If the packet is missing, QA cannot `PASS`.

## Timing

Estimated timing stays labeled `ESTIMATED` until actual narration timing is measured. A target runtime is not verified timing.

## Revisions

Failed reviews stay in `story-qa.json` history. Address the cited shots, then run QA again. The attempt limit comes from `credits.max_retries`. If the private project uses external authoring, Cursor does not rewrite the draft. Export `REVISE_EPISODE` only when the current draft began as a Claude `NEW_EPISODE` import. Otherwise export `NEW_EPISODE`. QA itself refuses a local or Cursor-seeded draft on an external-authoring project.

Do not start paid generation because automated QA passed.
