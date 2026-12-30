---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-013 Finding related notes by meaning

## Context
The `Inbox/` guardian looks for notes related to each idea, to spot overlaps and give them to the model as context. The first version counted shared keywords: it only found identical words, and template words (like "tasks") matched every index note.

## Decision and why
Search by **meaning** with *embeddings*: Ollama's `qwen3-embedding:0.6b` (multilingual and small; it fits on the GPU next to the 9B model) turns each note into a vector, and notes are compared with **cosine similarity**. The 5 most similar above `SIMILARITY_THRESHOLD` (0.5) are returned.
- Vectors are cached (`Agents/Scripts/.embeddings.json`, git-ignored) and only changed notes are recomputed.
- If the model doesn't answer, keyword search is the fallback.
- `--similar="text"` shows the 10 notes most similar to a text, to tune the threshold.

## Discarded alternatives
- Better keywords only (more stop words, IDF weights): still no synonyms or paraphrases.
- Asking the chat model to pick related notes: slow and unreliable with dozens of notes.
- A vector database: unnecessary for a few hundred notes; a JSON file is enough.

## Consequences
- The model has to be downloaded (`ollama pull qwen3-embedding:0.6b`).
- The threshold has to be tuned with real data. Measured on a real vault: a clearly related note scored 0.73, related-but-different notes 0.51-0.54, background noise 0.42-0.49, and an unrelated query stayed below 0.3.
