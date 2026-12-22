# Security policy

This repository is public. User creative projects are private by default.

## Do not commit

- `workspace/`
- `.env` or credential files
- Higgsfield or GitHub tokens
- Personal character references, narration samples, or generated media
- Account emails or billing details
- Private series data copied into `examples/` or other tracked paths

## Authentication

Use official Higgsfield account flows:

- Cursor Marketplace connector
- `higgsfield auth login`

Do not request passwords in Agent chat. Do not print access tokens. The engine never runs `higgsfield auth token`.

## Reporting

Open a private security advisory on the GitHub repository, or contact the maintainers without including live credentials in the report.

Public issues and pull requests are welcome for ordinary bugs and engine changes. Do not use a public issue to report a vulnerability or to share private project files.

If a secret was committed, stop. Do not rewrite history automatically. Rotate the credential and report the exposure.
