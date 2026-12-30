---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-002 Git to version the vault

## Context
Agents write in the vault and can make mistakes.

## Decision and why
The vault is a git repository. The routine commits every morning. I review changes with `git diff` and undo with git.

## Discarded alternatives
- Obsidian's file recovery only: no full history and no clear diffs.

## Consequences
- Every routine run leaves a restore point.
- Enables ADR-005 (sending the model only what changed).
