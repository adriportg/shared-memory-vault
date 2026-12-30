---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-011 Ideas flow from the phone

## Context
I want to assess ideas from my phone (a critical, realistic discussion) and have them land in the vault's `Inbox/`, without paying for APIs, leaving a computer on or buying hardware. No phone chat app can write in the vault.

## Decision and why
- **Discussion:** a **Gemini skill** ("Idea screening") with my screening rules and my compact profile as a Drive file (ADR-012). When I say "generate the note", it returns the note in a markdown **code block**.
- **Hand-off:** an **iOS Shortcut** ("Save idea") reads the clipboard and creates the file in the repository's `Inbox/` through the **GitHub API** (a fine-grained token limited to the vault repository and to *Contents*). Launched with Back Tap on the iPhone.
- **Arrival on the PC:** Obsidian Git (pull every 10 minutes) or the morning routine (pull at startup).
- **Screening:** the routine's `Inbox/` guardian: related notes, a second opinion from the local model, and "Ideas to decide" in the journal. **I make the decision**: in a window that opens at startup (or with `--ideas`), or by telling a Claude chat, which only writes `decision:`. The script carries it out (ADR-004).

## Discarded alternatives
- A WhatsApp bot: unofficial bridge that risks the phone number, and it needs a machine on 24/7.
- A local model on the iPhone as the judge: small models tend to agree with you and can't search the web; the opposite of critical screening.
- iCloud Drive as a mailbox: needs iCloud for Windows; GitHub is already in the system and keeps history.
- Sharing Gemini's answer: it shares a chat link or the rendered text, without `#` or `---`.

## Consequences
- Deciding has to be comfortable or it won't happen: hence the window.
- Zero cost and no extra hardware. Every idea stays in git with its date.
- The token lives in the Shortcut: renew it when it expires and revoke it if the phone is lost.
