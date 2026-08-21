# Tarot Router Curated Operating Context

## Purpose
Tarot Router is a context-aware, local-RAG Mixture of Agents. It reduces repeated prompt context by retrieving a small number of relevant local excerpts rather than sending entire project documents to every model.

## Dynamic Identity Model
- **Tarot cards are agent personas.** There are 20 ready Tarot agent cards with role capabilities such as coding, research, security, creative work, analysis, and routing.
- **Solomon's Keys are LLM/provider handles.** There are 20 reference-only handles. They never contain raw credential values.
- **No static pairing exists.** For every task, local RAG plus task capabilities dynamically matches the best eligible Tarot agent cards to verified Solomon LLM keys.

## Verified LLM Keys
- `key-codex-oauth`: Codex / gpt-5.6-terra; default final aggregation key.
- `key-nvidia-nim`: NVIDIA NIM / Nemotron; reasoning, research, coding specialist key.
- `key-nous-oauth`: Nous / Solar Pro 4 free; creative, planning, and general specialist key.
- `key-local-ollama`: local Ollama / llama3.2; local low-latency specialist key.

The other Solomon keys are present but excluded until their provider/model route is verified. A key being in the registry never proves it is free, billed, configured, or runnable.

## Dynamic RAG MoA Rules
1. Retrieve at most five local snippets and keep their combined excerpt budget at 3,200 characters by default.
2. Derive task capabilities from the user request, such as coding, research, reasoning, creative, security, or architecture.
3. Rank Tarot agent cards by role/capability fit.
4. Rank verified LLM keys by capability fit, reserve Codex for final synthesis, then produce dynamic card-to-key assignments without permanent bindings.
5. Run selected verified LLM keys in a bounded parallel stage, up to 20 capacity but never exceeding the number of verified keys.
6. Codex aggregates compact RAG evidence and agent reports after the specialist stage.

## Safety Boundary
Unverified keys are excluded. Tarot Router never creates accounts, changes billing, copies credentials, stores secret values, bypasses limits, or impersonates providers.
