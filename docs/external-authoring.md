---
layout: default
title: External authoring
description: Export a standalone Claude prompt, import the JSON response, and keep Cursor as the validation layer.
---

# External authoring

Some private projects set:

```yaml
authoring:
  mode: external
  writer: claude
```

In that mode Claude is the sole creative writer. Cursor loads project context, exports one self-contained prompt, validates the JSON response, records candidates, and runs the existing review gates. Cursor must not choose a topic, seed a plot, write or quote script lines, rewrite dialogue, summarize a Cursor story as the episode, or fall back to an internal writer.

A local draft, a Cursor-written script, or a revision of that draft is not a valid story source. Export `NEW_EPISODE` and let Claude invent the episode. Use `REVISE_EPISODE` only after a draft began as a Claude `NEW_EPISODE` import. A `NEW_EPISODE` prompt may list earlier titles as exclusions, but it does not include those scripts as a draft to continue.

Projects without this setting keep the internal authoring path.

If the private project imported Muse reel-style notes, the exported Claude prompt may include those notes as techniques. They are reference material. They do not choose the episode topic, and they do not replace the JSON story contract.

## User steps

1. Export a prompt.

```bash
agentic-video episode export-prompt --project my-series --episode ep01 --mode NEW_EPISODE
```

The prompt is written under the private episode `handoff/` folder. The first line is `BLANK: [BLANK]`. Only the user fills that field. Cursor must not invent a value for it. You can also pass the user text with `--blank`.

2. Optionally fill the first `BLANK` field if you want Claude to use, refer to, or follow up a story or topic. Leave `[BLANK]` unchanged when Claude should invent the episode. Then paste that Markdown file into a fresh Claude chat.

3. Save Claude's JSON response to a private file, for example the episode `handoff/claude-paste.json`. Do not save an unimported paste as `handoff/claude-response.json`.

4. Import and review it.

```bash
agentic-video episode import-response --project my-series --episode ep01 --from-file path/to/claude-paste.json
agentic-video episode qa --project my-series --episode ep01
```

If validation fails, export a correction prompt. If story QA fails on a Claude `NEW_EPISODE` lineage, export a revision prompt. If the current draft did not begin as a Claude `NEW_EPISODE` import, export `NEW_EPISODE` instead. Do not rewrite the story in Cursor, and do not put Cursor dialogue or a Cursor plot into the findings.

Create external episodes with placeholders only:

```bash
agentic-video episode create --project my-series --episode ep01
```

Do not pass `--script` or `--storyboard` from a Cursor draft.

```bash
agentic-video episode export-prompt --project my-series --episode ep01 --correction
```

```bash
agentic-video episode export-prompt --project my-series --episode ep01 --mode REVISE_EPISODE --findings "Shot 3 has no observable path for the key fact."
```

`REVISE_EPISODE` is rejected unless the current draft is a Claude `NEW_EPISODE` import or a later revision of that import. Findings must stay as evidence. They are not replacement lines or a new premise.

To keep an unused Claude candidate out of later prompts without importing it as a draft:

```bash
agentic-video episode ledger-record --project my-series --from-file path/to/alternate.json
```

A valid import is still `DRAFT. Not approved.` Human approval remains mandatory.
