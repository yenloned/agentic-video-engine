# Contributing

Thanks for helping improve the public production engine.

## Setup

```bash
python -m pip install -e ".[dev]"
pytest
python scripts/check_privacy.py
```

## Rules

- Keep creative examples generic and free of personal data
- Do not add Higgsfield credentials, GitHub tokens, or private media
- Tests must not call paid generation
- Do not invent provider commands, model IDs, or prices
- Prefer small, reviewable pull requests

## Pull requests

Describe the user-facing change, note any unverified provider behavior, and confirm that `workspace/` remains ignored.
