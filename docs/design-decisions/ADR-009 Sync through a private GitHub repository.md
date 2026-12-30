---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-009 Sync through a private GitHub repository

## Context
I also work on a laptop and want the vault on my phone and other machines. The vault is already a git repository (ADR-002).

## Decision and why
A private GitHub repository, branch `main`.
- **Main PC:** the morning routine runs `git pull --rebase --autostash` at the start, and `commit` + `push` at the end.
- **Other machines:** a clone with the Obsidian Git plugin (pull on open, automatic commit and push every few minutes).
- The routine compares against **its own last commit** (not just the last commit), and also counts as the day's changes the notes from commits made that day on another machine. That way it sees what I write on the laptop.

## Discarded alternatives
- Syncthing: syncs automatically without a cloud, but without history and with less visible conflicts.
- Obsidian Sync: paid.

## Consequences
- Editing the same note on two machines without syncing can cause git conflicts.
- `config_local.json` (secret calendar links), the log and the routine's state are not committed (`.gitignore`).
