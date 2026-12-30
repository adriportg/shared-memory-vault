---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-001 A single Obsidian vault as the source of truth

## Context
I use several AIs (Claude, Gemini, local models) and each one had its own context. I repeated instructions in every chat, and the built-in memory of a chat account can't be controlled or shared between tools.

## Decision and why
One Obsidian vault (local Markdown) with a PARA structure. Shared instructions live in [[AGENTS]] and what the AIs know about me in [[About me]]. The AIs read and write there; their built-in memory becomes secondary.

## Discarded alternatives
- Each tool's built-in memory: not shared between AIs, and I don't control it.
- Several vaults (one per project): duplicates information and complicates the routines.

## Consequences
- Everything important has to end up in a note ("if it only lives in a chat, it doesn't exist").
- Agents need access to the vault folder.
