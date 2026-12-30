---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-007 Calendar through a secret iCal link

## Context
I want the day's focus to take my calendar into account: work hours, deadlines and appointments. I use Google Calendar, synced with my phone.

## Decision and why
Every morning the routine downloads the **secret address in iCal format** of each Google calendar (read-only) and computes the busy hours within the working day (08:00–22:00 by default). Depending on free hours it shows 3 focus tasks (6 h or more), 2 (3–6 h) or 1 (under 3 h). The script decides, not the model (ADR-004). The links are stored in `Agents/Scripts/config_local.json`, which is git-ignored.

## Discarded alternatives
- Google Calendar API with OAuth: allows writing to the calendar, but it's more complex. Left for when I want to push tasks to the calendar.

## Consequences
- No permissions granted to the Google account. The secret link gives read access to whoever has it: don't share it or commit it.
- Read-only for now: vault tasks don't appear in the calendar.
