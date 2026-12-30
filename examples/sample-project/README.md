# Sample project

This is a public example of the private project layout. It is not a real user series.

`workspace/` is Git-ignored after `agentic-video init`, so clone users inspect this folder instead of a committed workspace copy. Copy the shape, not the placeholder story:

```text
sample-project/
  project.yaml
  characters.yaml
  character-bible.md
  art-style.md
  storytelling.md
  narrator.yaml
  narrator-bible.md
  scriptwriting-rules.md
  quality-checklist.md
  production-guidelines.md
  branding.md
  script.example.md
  storyboard.example.json
  references/
    README.md
    character-sheets/
    reel-style.md
  episodes/
    ep01/
      script.md
      storyboard.json
  outputs/
```

Create a real private project with:

```bash
agentic-video project create my-series
```

That command writes into Git-ignored `workspace/projects/my-series/`. Do not commit private characters, scripts, sheets, or outputs.

If the series needs character references, store approved sheets in `references/character-sheets/<character-id>/` and check them with `agentic-video project sheets my-series check`.

If the series uses Instagram reel style as a reference, keep the Muse notes in `references/reel-style.md`. Check them with `agentic-video project reel-reference my-series check`. Public examples use placeholder page names only.
