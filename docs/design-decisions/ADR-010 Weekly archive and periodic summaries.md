---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-010 Weekly archive and periodic summaries

## Context
The routine creates a journal and a log every day, and agents create session summaries. Over time `Journal/` and `Agents/` fill up. Space isn't the problem (2-3 KB per journal, under 1 MB a year, and git keeps the whole history anyway); clutter and the lack of an overview are.

## Decision and why
- Journals, logs and sessions older than 7 days are **moved** to `Archive/` by year and month. Not deleted: they stay in git and in Obsidian search, and links keep working.
- The routine generates **weekly, monthly and yearly summaries** in `Agents/Summaries/`, each from the previous level (logs → week → month → year). The local model writes them, which is what it does well (ADR-004).
- Continuous sync with Obsidian Git on every machine (pull and push every 10 minutes). The routine retries if git is busy.

## Discarded alternatives
- Deleting old journals: saves no space in the repository and breaks the never-delete rule.
- Merging a week's journals into one file: breaks links and mixes data with summary.
- An autonomous agent reorganising the vault: too risky with a local model.

## Consequences
- `Journal/` and `Agents/` only show the last week.
- The summaries are useful for reviewing, for the CV and for writing about projects.
- If the local model doesn't answer, summaries are created with links and a "not written" note.
