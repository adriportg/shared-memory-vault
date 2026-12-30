---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-005 Send the model only each note's changes

## Context
With the full note, the model couldn't tell new content from old and summarised whole topics as "done yesterday".

## Decision and why
For existing notes, the script sends only the lines added or changed since the routine's last commit (`git diff`). New notes are sent whole.

## Discarded alternatives
- Full note: more context and wrong summaries.
- Modification date alone: it doesn't say what changed.

## Consequences
- Accurate logs and small requests.
- Depends on the routine committing every morning (ADR-002).
