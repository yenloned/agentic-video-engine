---
layout: default
title: Higgsfield integration
description: Connect Higgsfield through Cursor Marketplace or the official CLI without pasting tokens into chat.
---

# Higgsfield integration

Sources checked on 2026-12-22:

- https://higgsfield.ai/creator-hub/help-center/integrations/how-do-i-connect-higgsfield-to-ai-agent
- https://higgsfield.ai/creator-hub/help-center/integrations/how-do-i-access-higgsfield-via-cli
- https://higgsfield.ai/creator-hub/help-center/integrations/what-is-higgsfield-mcp
- https://higgsfield.ai/creator-hub/help-center/credits/how-credits-work
- Official CLI help from `@higgsfield/cli` 1.2.5

## Connection options

| Path | How | API key |
| --- | --- | --- |
| Cursor Marketplace | Customize → Marketplace → Higgsfield → Add → sign in | Not required |
| MCP URL | `https://mcp.higgsfield.ai/mcp` | Not required |
| Official CLI | `npm install -g @higgsfield/cli` then `higgsfield auth login` | Not required |

The Higgsfield API is a separate product that uses API keys. This MVP does not use it.

## Verified CLI commands

These commands exist on CLI 1.2.5:

```text
higgsfield account status --json
higgsfield model list [--image|--video|--audio] --json
higgsfield model get <job_type> --json
higgsfield generate cost <job_type> ... --json
higgsfield generate create <job_type> ... --json
higgsfield generate get <job_id> --json
higgsfield generate wait <job_id> --json
higgsfield upload create <path>
higgsfield workspace list
higgsfield workspace set <workspace_id>
```

The engine never calls `higgsfield auth token`.

## Credits

Every MCP or CLI generation deducts credits. Website Unlimited and free generations do not apply.

Estimate cost before create:

```bash
higgsfield generate cost <model> --prompt "..." --json
```

If cost estimation fails, paid generation stops.

## Model discovery

Do not hardcode a production model. Run:

```bash
higgsfield model list --video --json
```

Happy Wan is documented on the Higgsfield API and in Higgsfield's December 2026 agent-pipeline article as `happy_wan` on MCP. The current CLI `MODELS.md` snapshot used during implementation listed Wan 2.6 (`wan2_6`) and Wan 2.7 (`wan2_7`) and did not list `happy_wan`. Live availability is therefore **UNTESTED** until `higgsfield model list` succeeds on an authenticated account.

## Spending limitation

Higgsfield documents that there is no native credit cap for agents. Prompt instructions are not a hard limit. This engine adds local budget checks for `agentic-video` commands only.
