---
type: decision
created: 2026-12-29
status: accepted
tags: [adr]
---
# ADR-003 Local model instead of a paid API

## Context
I don't want to pay for the automation. The free Gemini tier ran out of daily quota with an agent (many requests per task).

## Decision and why
A local model with Ollama on a 12 GB GPU: `qwen3.5:9b` with a 64K context (a custom model built with a Modelfile). Chosen because its hybrid architecture uses little VRAM with long contexts.

## Discarded alternatives
- Qwen3 8B: 40K max context, below the 64K the agent framework I tested required.
- Qwen3 4B: not capable enough for multi-step tasks.
- Paid API (Gemini or Anthropic): better quality, but it costs money.

## Consequences
- Free and private.
- Limited quality: not good enough as an autonomous agent (see ADR-004).
