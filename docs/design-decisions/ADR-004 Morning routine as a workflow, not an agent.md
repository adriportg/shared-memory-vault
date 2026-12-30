---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-004 Morning routine as a workflow, not an agent

## Context
Running an agent framework (Hermes) with the local model, the routine made up content and bypassed a `write_file` protection by using the terminal. A 9B model is not reliable at deciding the steps on its own.

## Decision and why
A Python script (see `Agents/Routines.md`): it collects the data and computes focus, dates, habits and audit deterministically. The model only writes text, in a single message and without tools. It only writes in `Agents/` and `Journal/`, never overwriting.

## Discarded alternatives
- An agent with the local model: tried and discarded (see context).
- An agent with a paid API: discarded because of cost (ADR-003).

## Consequences
- Reliable and cheap in context: the model only receives data that is already summarised.
- Less flexible: behaviour changes are made in code.
