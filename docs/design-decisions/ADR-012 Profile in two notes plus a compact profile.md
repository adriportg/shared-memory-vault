---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-012 Profile in two notes plus a compact profile

## Context
I want every AI I use to answer in a very personalised way, in content and in how it explains. In two weeks `About me` barely grew (only when an agent "remembered") and an unconfirmed deduction appeared. Also, Gemini can't read the vault.

## Decision and why
- **Two notes in `Memory/`:** [[About me]] (facts) and [[How I learn]] (answer structure, level per topic, how I learn, examples of answers I liked and didn't). What changes an answer most is its shape, not the facts.
- **My corrections as the engine:** when I correct an agent, it proposes the exact line and asks "shall I save it to your profile?". It only writes after my yes. No deductions.
- **Monthly profile session:** the journal suggests it with the month's summary; an agent asks me 3-5 questions to bring it up to date.
- **Compact profile:** every day, only if something changed, the routine generates `Agents/Compact profile.md` (rules, profile and active projects, without internal marks) and copies it to Google Drive, where the Gemini skill reads it and stays up to date.

## Discarded alternatives
- Importing the GitHub repository into Gemini: a fixed snapshot (doesn't sync) and doesn't work on mobile.
- Pasting the profile by hand into each AI's instructions: goes stale.

## Consequences
- The profile grows with use, always with my confirmation.
- Gemini sees any profile change the next day.
