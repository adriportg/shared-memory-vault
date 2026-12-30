---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-008 Code outside the vault

## Context
I want to keep my code, structures and design decisions as an engineering knowledge base, and code projects have their own git repositories.

## Decision and why
Each project's code lives outside the vault, in its own repository under a fixed parent folder where the vault also lives (for example `~/projects/`). The project's index note stores `repo` and `code_path`. The vault holds the knowledge about the code: ADRs, reusable snippets (`Resources/Code/`) and project status.

## Discarded alternatives
- Code inside the vault: Obsidian would index dependencies and build output, and there would be git repositories nested inside the vault's repository.

## Consequences
- Coding agents work in the repository folder and read the vault by its path (the repository's `CLAUDE.md` → [[AGENTS]]).
- Reusable pieces have to be moved to `Resources/Code/` on purpose.
