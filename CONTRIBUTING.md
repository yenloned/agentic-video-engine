# Contributing

This is an open-source project. Anyone can fork the repository and open a pull request.

You do not need to be a collaborator. Public pull requests against `main` are welcome.

## How to open a pull request

1. Fork [yenloned/agentic-video-engine](https://github.com/yenloned/agentic-video-engine).
2. Clone your fork.
3. Create a branch for the change.
4. Edit only public engine, docs, templates, examples, or tests. Keep `examples/sample-project/` generic; it is the public layout for Git-ignored `workspace/` projects.
5. Run the checks below.
6. Push the branch to your fork.
7. Open a pull request against `main`.

Keep pull requests small and reviewable. Describe the user-facing change, note any unverified provider behavior, and confirm that `workspace/` remains ignored.

## Setup

```bash
python -m pip install -e ".[dev]"
pytest
python scripts/check_privacy.py
```

## What belongs in a pull request

- Public production engine code
- Public templates and generic examples, including `examples/sample-project/`
- Documentation, tests, and GitHub workflows

## What must stay private

Do not include:

- `workspace/` or any private creative project
- `.env` files, credentials, or tokens
- Personal characters, scripts, reference images, narration samples, or generated media
- Higgsfield account details, billing details, or live job data

## Rules

- Keep creative examples generic and free of personal data
- Do not add Higgsfield credentials, GitHub tokens, or private media
- Tests must not call paid generation
- Do not invent provider commands, model IDs, or prices
- Prefer small, reviewable pull requests
- Follow the [Code of Conduct](CODE_OF_CONDUCT.md)

## Review

Maintainers review incoming pull requests. GitHub Actions runs tests on pull requests, including pull requests from forks.

First-time contributor workflows may wait for maintainer approval before Actions run. That is expected.
