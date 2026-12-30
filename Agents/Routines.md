---
type: instructions
created: 2026-12-29
tags: [agents, routine]
---
# Routines

## Morning routine (`Agents/Scripts/morning_routine.py`)
A Python **workflow**, not an agent: the script decides every step and the local model only writes text. It runs once a day, when the PC starts.

**What it does, in order:**
1. `git pull` (changes from other machines and ideas from the phone).
2. **Inbox guardian:** adds the idea frontmatter to notes without it, carries out the `decision:` fields already filled in, and writes a second opinion for each new idea (related notes by meaning plus the local model).
3. **Logs** for each day since the last run, from session summaries and the lines that changed in each note (`git diff` against the routine's last commit).
4. **Journal** for today: review, agenda, focus tasks (fewer on busy days), upcoming dates, ideas to decide, habits and a vault audit.
5. **Summaries** (weekly, monthly, yearly) in `Agents/Summaries/`, and the **compact profile** in `Agents/Compact profile.md`, copied to Google Drive if configured.
6. **Ideas window**, if there are ideas to decide.
7. **Archive:** journals, logs and sessions older than 7 days move to `Archive/` by year and month.
8. `git commit` and `git push`.

**Rules it follows:** it only writes in `Agents/` and `Journal/`, plus the guardian's changes in `Inbox/`. It never overwrites (except the generated compact profile) and never deletes: it only creates and moves.

## Setup
1. Python 3 and git. Optional, for the calendar: `pip install icalendar recurring-ical-events`.
2. [Ollama](https://ollama.com) with a chat model and the embedding model:
   - `ollama pull qwen3.5:9b`, then set `MODEL` in the script. For a 64K context, create your own model with a Modelfile (`FROM qwen3.5:9b` and `PARAMETER num_ctx 65536`) and use its name.
   - `ollama pull qwen3-embedding:0.6b`
   - With no model, the routine still runs and writes everything that doesn't need AI.
3. Copy `Agents/Scripts/config_local.example.json` to `config_local.json` and fill it in. All fields are optional: delete the ones you don't use, so the example values are not used.
   - `name` and `language`: used in the prompts and the compact profile.
   - `calendars`: secret iCal addresses (in Google Calendar: settings of each calendar → *Secret address in iCal format*). **Never commit them.**
   - `workday`: the hours used to compute how busy you are.
   - `profile_copy`: a Google Drive folder for the compact profile.
   - `ideas_window`: `false` to stop the window from opening at startup.
4. Try it without writing anything: `python Agents/Scripts/morning_routine.py --test --no-ai`
5. Run it at logon. On Windows, with Task Scheduler:
   `schtasks /create /tn "Vault routine" /sc onlogon /delay 0002:00 /tr "pythonw \"C:\path\to\vault\Agents\Scripts\morning_routine.py\""`
6. Optional: a desktop shortcut to `pythonw "...\morning_routine.py" --ideas` opens the ideas window at any time.

## Tuning
- `--similar="some text"` lists the 10 notes closest in meaning, to tune `SIMILARITY_THRESHOLD` (0.5 by default).
- `--test --data` shows exactly what the model receives.
- Errors go to `Agents/Scripts/routine.log`.
