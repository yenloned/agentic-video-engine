---
layout: default
title: Integration status
description: Verified and untested Higgsfield and local assembly capabilities for Agentic Video Engine.
---

# Integration status

Checked 2026-12-22 on the implementation machine. No Higgsfield credits were spent.

| Capability | Status | Notes |
| --- | --- | --- |
| Cursor Marketplace connection | UNTESTED | Higgsfield MCP tools were not available in this session |
| Official CLI installed globally | UNSUPPORTED | `higgsfield` was not on PATH. A temporary inspect install of `@higgsfield/cli@1.2.5` succeeded |
| CLI account authorization | AUTH_REQUIRED | `workspace list` asked for `higgsfield auth login` |
| Billing workspace selection | AUTH_REQUIRED | CLI reported no workspace selected |
| Available models | AUTH_REQUIRED | `model list` requires auth/workspace |
| Image generation | UNTESTED | Not executed; would consume credits |
| Happy Wan video generation | UNKNOWN | Documented on API/MCP sources; not confirmed by live `model list` |
| Audio generation | UNTESTED | CLI documents audio models; live catalog not queried |
| Credit balance | AUTH_REQUIRED | `account status` documents credits; live call blocked |
| Cost estimation | AUTH_REQUIRED | `generate cost` exists; live quote not retrieved |
| Job status tracking | UNTESTED | `generate get` / `wait` exist |
| Local asset retrieval | UNTESTED | Depends on completed job URLs |
| Offline assembly | VERIFIED | Local FFmpeg fixture test |
| Privacy gitignore | VERIFIED | `workspace/` ignored after Git init; public layout lives in `examples/sample-project/` |

Do not treat the complete paid pipeline as working until the AUTH_REQUIRED rows are rechecked after login.
