---
layout: default
title: Architecture
description: Public production engine and private creative workspace for the Agentic Video Engine.
---

# Architecture

The repository has two layers.

## Layer A: public production engine

`engine/` contains provider adapters, preflight, generation, approvals, credits, assets, state, FFmpeg assembly, and validation. It has no hardcoded creative identities.

## Layer B: private customization

`workspace/projects/<name>/` holds characters, art style, narrator settings, scripts, storyboards, generated media, and manifests.

The engine reads those files. Users do not need to edit engine source to change a series.

## Persistence

Episode state lives in `manifest.json` on disk. Chat memory is not authoritative.

## Providers

The MVP implements Higgsfield only. Other providers can be added behind `GenerationProvider` later.

## Privacy

`workspace/` is created at runtime and ignored by Git. Public templates in `templates/` are copied, never customized in place.
