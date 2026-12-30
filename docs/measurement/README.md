# Does the shared vault pay off? A small measurement

A case study on my own vault (December 2026), not a benchmark.

## Setup
- **Model:** local `qwen3.5:9b` with a 64K context, through Ollama, on a 12 GB GPU.
- **5 tasks**, each a 2-message conversation: next step in a code project, resume the last session, explain a technical concept, assess a hardware idea, and a control task that needs no personal context (converting dBm to mW).
- **3 conditions:**
  - **A, no vault:** a fresh chat plus a paragraph of context written by hand, like a careful user would.
  - **B, full vault:** the chat first reads `AGENTS.md`, the profile and the task's notes in full.
  - **C, just enough context:** only the shared rules and the relevant agent's section of `AGENTS.md`, the profile, and only the needed sections of other notes (e.g. a guide's progress list and current task).
- **3 repetitions** per task and condition: 45 conversations.
- **Tokens:** exact input and output counts from Ollama for every message. Ollama reuses its prompt cache and then only counts new tokens, so each request starts with a random id to force a full count: the numbers are what is actually sent.
- **Quality:** a 5-criterion rubric (correctness, fit to me, use of context, actionable, honesty), scored 1-5 by a large model in a fresh chat with no memory, blind to the condition, all 45 conversations at once. It received the user's profile and a reference of what is true for each task. I checked the "fit to me" scores by hand on a sample.

## Results

| Task | Tokens A / B / C | Score A / B / C |
|---|---|---|
| Next step in a project | 5,374 / 65,661 / 18,049 | 1.6 / 3.2 / 2.3 |
| Resume last session | 3,462 / 12,753 / 9,630 | 2.0 / 3.1 / 3.0 |
| Explain a concept | 3,929 / 16,419 / 9,733 | 3.5 / 2.7 / 3.1 |
| Assess an idea | 5,073 / 11,603 / 7,051 | 2.3 / 1.9 / 2.3 |
| Control (no context needed) | 1,448 / 10,938 / 6,103 | 4.1 / 4.2 / 4.5 |

Tokens are the total over the conversation (every message resends the whole chat), averaged over repetitions.

![Cumulative tokens per message](tokens_per_message.png)

![Mean score by criterion](scores_by_criterion.png)

## What I learned
- **Reading the whole vault costs 2-12× more tokens.** Almost all of it depends on which notes are loaded: one long project guide was ~22,000 tokens, resent with every message.
- **The vault wins where it knows what you don't remember:** project status and the last session. Without it, the model makes up what's pending.
- **Just enough context costs 25-72% less than the full vault and scores the same or slightly better** overall (best on fit and honesty). Removing other agents' instructions removed errors like invented quotes "from class", copied from note-taking conventions the model had read.
- **Cutting has a cost too:** in the project task, reading only part of the guide made the model miss a pending commit. Information about a task is sometimes spread around.
- **The model is the ceiling:** with any context, the 9B model made technical mistakes. The vault tells it who you are; it doesn't teach it the subject.
- **A 9B model is not a usable judge:** it scored 0.9-1.8 points higher than the large model, and the first version of the judge penalised true facts because it had not been given the profile.

## Limitations
One user, 5 tasks, 3 repetitions (half-point differences may be noise), fixed follow-up messages (in a real chat without the vault you would correct and re-explain more), one external judge, and a small local model: a large chat model probably uses context better and gets less distracted by long instructions.
