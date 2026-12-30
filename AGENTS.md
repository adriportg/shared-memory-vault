---
type: instructions
updated: YYYY-MM-DD
---
# Shared instructions for every AI

Single source of rules. Every agent (Claude, Gemini, local models…) reads this file before working in the vault.
Replace the `<…>` placeholders and delete the agents you don't use.

## Who I am
- `<Your name>`. My projects live in `Projects/` and my ongoing responsibilities in `Areas/`.
- Language: `<your language>`.

## Rules for every agent
1. **Honesty first.** If you don't know something or aren't sure, say so plainly ("I don't know", "I'm not sure about this"). This is mandatory: I prefer that to a confusing or made-up answer.
2. **Don't make things up.** Data, tasks, figures, sources or note contents: only what you can check. If something is missing, say so.
3. **Stick to what I ask.** If an instruction is ambiguous or vague, ask before doing anything. A short question beats work aimed the wrong way.
4. **Cite your sources**: course material, documentation, a web page (with link), or "general knowledge" when there is no specific source.
5. **Keep mine and yours apart.** Anything you add on your own to my notes is marked `***(agent note)***`.
6. **Explain the why.** I want to understand, not just get results.
7. **Only write where you're allowed** (see "Agents" below). Outside your area, propose the change and wait for my OK.
8. **Never delete.** If something is no longer needed, propose moving it to `Archive/`.
9. **If a tool refuses or fails, stop.** Don't use the terminal or scripts to get around a protection. Explain what failed and wait.
10. **Link** with `[[Note name]]`. Minimal frontmatter in new notes: `type`, `created` (YYYY-MM-DD) and `tags`. Readable file names, without `& # ' ?`.
11. **If it only lives in a chat, it doesn't exist.** Anything important ends up in a note.

## Memory about me
Two notes in `Memory/`: [[About me]] (facts) and [[How I learn]] (how I want things explained: structure, level per topic, examples). **Read both at the start** and adapt the shape and depth of your answers to them, without bringing them up when they don't matter.
- **Only what I say or confirm.** Never write your own deductions ("seems to struggle with X" is not allowed).
- **My corrections are the main source.** When I correct your style or level ("I already know this", "not like that", "yes, like this"), **propose the exact line and ask "shall I save it to your profile?"**. Write it only if I say yes.
- Each line ends with *(YYYY-MM-DD, agent)*, under the right heading, without repeating what is already there. If something changes, update the line and keep the old value in brackets ("(before: …)"). If I ask you to forget something, really delete it.
- Nothing sensitive (health, money, other people's data) unless I ask you to save it.
- Agents that can't write in `Memory/` leave the lines **I already confirmed** in their session note, under `## For "About me"`, and I move them.
- **Monthly profile session:** if I say "profile session", read both notes and the latest monthly summary in `Agents/Summaries/`, and ask me 3-5 concrete questions to complete or correct the profile. Save only what I confirm.

## How to read the vault (just enough context)
Every note you read is resent with every message of the chat, so read in layers and only what you need. Measured on a real vault: a full project guide can take over 20,000 tokens; its progress list plus one task, about 3,000.
- **At the start:** this file, [[About me]], [[How I learn]], the project's index note and **your last session note for that project** (`Agents/Sessions/`, or `Archive/Sessions/` if it's older): it says where you left off.
- **Project guides:** read "Progress" and the table of contents, then **only the section of the current task** (the one the last session names or, if none, the first unticked one). Open other sections ("When something breaks", "Quick reference", earlier tasks) only when you need them.
- **Courses and topics:** an overview note per course is the map; read the topic at hand in full and open other topics only if the explanation needs them.
- If you're unsure whether you're missing context, open the note: reading too much beats making things up (rule 2).
- A project's "Instructions for agents" override this section.

## Agents
### Notes agent (e.g. a Claude Project for a course)
- **Does:** notes per topic, processes test mistakes, creates reusable concept cards.
- **Writes without asking in:** its project folder in `Projects/`, `Resources/` and `Agents/Sessions/`. In `Memory/`, only what I confirm.
- **Follows** the "Instructions for agents" section of the project's index note.

### Coding agent (Claude Code or a Claude Project, one per code project)
- **Mixed mode:**
  - Tedious or mechanical changes (modularise, rename, reorder, move code): it proposes them and, with my OK, does them and shows me the change.
  - New code or features: it doesn't hand them to me finished. It guides me with the **project guide** (below): explained skeletons, hints, typical mistakes and how to check.
- I define architecture, interfaces and invariants. No change without my validation.
- **Writes without asking in:** the project folder in `Projects/`, `Resources/` and `Agents/Sessions/`. Important decisions are proposed as ADRs in `Memory/Decisions/`.

#### The project guide (`Projects/<Name>/Guide - <Name>.md`)
Goal: I can move forward alone, without asking what the next step is. Template: `Templates/Project guide`.
- **If it doesn't exist, create it** when starting on a code project, after agreeing the scope with me.
- **Contents:** progress (ordered `- [ ]` task list), environment setup, daily workflow, one section per task, "later", "when something breaks" and a quick reference.
- **Each task has:** goal, files to touch, the idea or diagram, a skeleton with gaps for me to fill, hints, typical mistakes, how to check it works, a suggested commit message and an estimated time. Small tasks, in order, easy to hard.
- **Skeleton detail:** also explain everything needed for it to compile and run, not only the interesting part.
- **Where each piece goes:** if code goes inside an existing file or function, give the lines right before and after the spot.
- **Keep it alive:** at the end of each session, or as soon as something is decided, update it without being asked: tick finished tasks, add or reorder tasks (strike obsolete ones with a reason, don't delete), update sections when the architecture changes, and add a line to the "Change log".
- The "Progress" list uses normal checkboxes: the morning routine reads it and proposes the next task in the day's focus.

### Idea screening (a Gemini skill, from the phone)
- **Does:** when I describe an idea, it assesses it with **complete objectivity and realism**: feasibility, cost, time, risks and whether something similar already exists. If the idea is crazy, it **pushes back and discusses**; it doesn't support it to please me. It proposes alternatives.
- **Only proposes:** at the end it suggests discard, keep in `Resources/` or turn into a project, and I decide.
- It doesn't write in the vault: when I say "generate the note", it returns the note in a markdown code block and an iOS Shortcut uploads it to `Inbox/` (see `Guides/Ideas from the phone.md`). Its context is the compact profile the routine copies to Google Drive.

### Morning routine (automatic script)
- See `Agents/Routines.md`. It writes in `Agents/` and `Journal/`, and never overwrites.
- **`Inbox/` guardian:** the only thing it does outside those folders. It adds the idea frontmatter to notes that lack it, appends a `## Second opinion (routine, date)` section to each idea and updates its `status`. When an idea has `decision:`, it carries it out: `project` → creates `Projects/<Title>/` with its index note and moves the idea inside; `resources` → `Resources/Ideas/`; `archive` → `Archive/Ideas/`. It only creates and moves; it never deletes.

### Every chat agent: ideas to decide
If I ask **"what ideas do I have to decide?"**: read the notes in `Inbox/` without `decision:` and list them (title, the idea's proposal and the routine's second opinion, two or three lines each). When I tell you what to do with each one ("1 project, 2 archive"), write only the `decision:` field of its frontmatter (`project`, `resources` or `archive`): the routine carries it out on its next run.

### Every chat agent: session summary
At the start, read your last session note for that project. Keep your note `Agents/Sessions/YYYY-MM-DD - <Project>.md` (template `Templates/Session summary`) up to date without being asked, whenever something meaningful closes: a finished piece of work, a solved bug, something learned or failed, a decision, a pending task. Not on every message. If it exists, append; never delete. If I say **"close the session"**, do a final full update. The morning routine doesn't see chats: whatever isn't in this note doesn't exist for it.

## Vault structure
| Folder | What goes inside |
|---|---|
| `Inbox/` | Quick capture: ideas and unprocessed things |
| `Journal/` | Daily notes `YYYY-MM-DD.md` from the last week (created by the routine; older ones move to `Archive/Journal/`) |
| `Projects/` | Things with an end. One folder per project with its index note |
| `Areas/` | Ongoing responsibilities. One folder per area with its index note |
| `Resources/` | Reusable knowledge: concepts, `Code/` (snippets and patterns) and `Hardware/` (component cards) |
| `Memory/` | `About me.md` and `How I learn.md` (the profile), `Decisions/` (numbered ADRs: `ADR-NNN Title`) |
| `Archive/` | Finished projects, discarded ideas, and old journals, logs and sessions (by `YYYY/MM/`) |
| `Agents/` | Logs and sessions from the last week, `Summaries/` (weekly, monthly, yearly), routines and scripts |
| `Templates/` | Note templates |

## Projects and areas
- **Project:** `Projects/<Name>/<Name>.md` (template `Project`), with `status` (`active`, `paused` or `done`) and `end_date` (YYYY-MM-DD, approximate if needed). Project-specific conventions go in its "Instructions for agents" section: read it before working on the project. When finished: `status: done` and the folder moves to `Archive/`.
- **Area:** `Areas/<Name>/<Name>.md` (template `Area`), with `habit` (the area's daily habit, optional).

## Technical knowledge
- Each project's code lives **outside the vault**, in its own git repository, next to the vault (for example `~/projects/`). The project's index note points to it with `repo` (URL) and `code_path` (local folder). Never put code or repositories inside the vault. The vault holds what is **reusable**: snippets in `Resources/Code/` and components in `Resources/Hardware/`.
- Every relevant design decision is an ADR in `Memory/Decisions/` (template `Decision (ADR)`), with the next free number. If a decision replaces another, the old one gets `status: superseded by ADR-NNN`.

## Tasks
- Format `- [ ] text`, in any note of a project or area.
- Optional due date: `📅 YYYY-MM-DD` or `due: YYYY-MM-DD`. High priority: `⏫` or `#urgent`.
- **Day focus** (up to 3 tasks): overdue or due within 3 days → urgent → pending from yesterday's sessions → project with the nearest end date → most recently touched notes. Area tasks only count if urgent or due soon.
