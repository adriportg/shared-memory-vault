# shared-memory-vault

**One Obsidian vault as shared memory for all your AIs.** Claude, Gemini and local models read the same rules, the same profile and the same project notes, so you stop re-explaining yourself in every chat, and nothing important stays trapped inside one tool.

This is the skeleton of the system I use every day, with my personal data removed. Copy it, adapt it, break it.

## What's inside

| Piece | What it does |
|---|---|
| `AGENTS.md` | One rule book for every AI: honesty first, never invent, ask when unclear, cite sources, never delete, and which agent writes where |
| `Memory/` | Your profile in two notes: **About me** (facts) and **How I learn** (how you want things explained). It grows only with what you confirm |
| `Memory/Decisions/` | Empty: your own decisions (ADRs) go here as you use the system |
| `Templates/` | Project, area, idea, ADR, session summary, project guide, journal… |
| `Guides/` | Step-by-step guides, e.g. sending ideas from your phone to the vault |
| `docs/design-decisions/` | Not part of the vault: the 13 decisions behind this kit (*why* each piece exists and what was discarded), if you're curious |
| PARA folders | `Inbox`, `Journal`, `Projects`, `Areas`, `Resources`, `Archive`, plus `Agents/` for logs, sessions and summaries |

## How it works

![How the pieces fit together](docs/architecture.png)

```
          ┌──────────────── Obsidian vault (Markdown + git) ────────────────┐
          │  AGENTS.md · Memory/ (profile, decisions) · Projects/ · Inbox/  │
          └──────▲──────────────────▲──────────────────────▲────────────────┘
                 │ read/write       │ compact profile      │ pull · commit · push
          Claude Projects /    Gemini skill            Morning routine (Python)
          Claude Code          (via Google Drive)      + local model (Ollama)
                                     ▲
                    iPhone Shortcut ─┘ ideas → GitHub API → Inbox/
```

- **Chat agents** (Claude Projects, Claude Code) read `AGENTS.md` and the profile at the start, work in their project's folder and leave a session summary.
- **A morning routine** (a Python *workflow*, not an agent: the script decides the steps, a local model only writes text) builds a daily journal: yesterday's review from git diffs, calendar-aware focus tasks, upcoming deadlines, habits and a vault audit. It also archives old notes, writes weekly/monthly/yearly summaries, and screens new ideas with a second opinion and related notes found by **embeddings**.
- **Ideas from the phone:** discuss an idea with a Gemini skill that knows your profile, then one tap saves it to `Inbox/` through the GitHub API ([get the Shortcut](https://www.icloud.com/shortcuts/7011ba6b470e4c3c82bb848467bcdf92); it asks for your repository and token when you add it). You decide in a small window on the PC; the script creates the project or archives it.

Everything is free: local models on a consumer GPU (12 GB), GitHub private repo, Obsidian.

## Does it pay off? I measured it

I compared the same 5 tasks with no vault, with the full vault, and with **just enough context**, on a local 9B model, counting exact tokens and having a large model score the answers blind.

| | No vault | Full vault | Just enough context |
|---|---|---|---|
| Tokens (relative) | 1× | 2-12× | 1.4-4× |
| Tasks that need your state (project status, last session) | makes things up | best | close to best |
| Tasks that don't need it | fine | costs more, no better | costs less than full, slightly better |

**And compared with a chat app's built-in memory?** A just-enough vault costs about the same: Claude's own memory of one of my projects was a 1,100-token index, or 4,500 tokens if every memory file were read; the vault, 2,200 lean or 4,600 full. The real cost is loading long notes whole (one project guide: 26,000).

![Vault versus built-in memory, in tokens](docs/measurement/vault_vs_builtin_memory.png)

**More context is not better context.** Give the model the state and preferences it can't know, not everything you have, and measure it. That is why `AGENTS.md` tells agents to read in layers. Full method, numbers and limitations: [docs/measurement](docs/measurement/README.md).

## Quick start

1. **Clone** this repo, or use it as a template, and open the folder as a vault in [Obsidian](https://obsidian.md).
2. **Fill in** `Memory/About me.md` and `Memory/How I learn.md`, and the `<…>` placeholders in `AGENTS.md`. Delete the agents you don't use.
3. **Point your AIs at it:**
   - *Claude Project:* in its instructions, "Read `AGENTS.md` and `Memory/` from my vault at <path> at the start of every chat and follow their rules."
   - *Claude Code / coding agents:* add a `CLAUDE.md` to each code repository pointing to `../<vault>/AGENTS.md`.
   - *Gemini:* create a skill and attach the compact profile from Google Drive (see the guide).
4. **Version it:** `git init -b main` (the phone Shortcut writes to the `main` branch), push to a **private** repo, and install the *Obsidian Git* plugin for auto-sync.
5. *(Optional)* Set up the morning routine and the phone flow (see below).

## Morning routine

`Agents/Scripts/morning_routine.py` needs Python 3, git and, for the AI parts, [Ollama](https://ollama.com) with a chat model (I use `qwen3.5:9b` with a 64K context) and `qwen3-embedding:0.6b`. Without a model it still writes everything that doesn't need AI. Setup, flags and scheduling are in [`Agents/Routines.md`](Agents/Routines.md).

```
python Agents/Scripts/morning_routine.py --test --no-ai     # see what it would do, writing nothing
```

## Principles

- **If it only lives in a chat, it doesn't exist.** Important things end up in a note.
- **Workflows over agents** for anything automatic with small local models.
- **Never delete, only move.** Git keeps everything; any agent mistake can be undone.
- **The AI advises, you decide, the code executes.**
- **Secrets never go to git:** calendar links, tokens and local config are in `.gitignore`.

## License

[MIT](LICENSE) © 2026 Adrián Pulido Ortega
