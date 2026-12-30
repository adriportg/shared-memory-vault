---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-006 A generic system based on projects with an end date

## Context
The first version of the routine was designed around my master's degree (tests and subjects), but the system should outlive it.

## Decision and why
Everything with an end is a project with an index note, `status` and `end_date`. Each project's own conventions go in its "Instructions for agents" section. Focus is chosen with generic rules: dates, urgency, pending tasks, project end and recent activity.

## Discarded alternatives
- Degree-specific logic in the routine: it doesn't survive the degree.

## Consequences
- The degree is just another project.
- To prioritise something, mark it with `⏫` or a date.
