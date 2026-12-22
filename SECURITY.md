# Security policy

This repository is public. User creative projects are private by default.

## Do not commit

- `workspace/`
- `.env` or credential files
- Higgsfield or GitHub tokens
- Personal character references, narration samples, or generated media
- Account emails or billing details

## Authentication

Use official Higgsfield account flows:

- Cursor Marketplace connector
- `higgsfield auth login`

Do not request passwords in Agent chat. Do not print access tokens. The engine never runs `higgsfield auth token`.

## Reporting

Open a private security advisory on the GitHub repository, or contact the maintainers without including live credentials in the report.

If a secret was committed, stop. Do not rewrite history automatically. Rotate the credential and report the exposure.
