# Tarot Router — Warden Design Authority

This component implements Warden's executable blueprint, generated 2026-08-20.

## Identity

Tarot Router is a standalone, standard-library Python provider-deck component. It is not a generic MoA preset and does not create accounts, acquire credentials, evade rate limits, solve CAPTCHAs, or rotate identities.

## Roles

- **The High Priestess — Codex / gpt-5.6-terra:** final aggregator. It synthesizes candidate reports when available.
- **The Seeker — local Ollama / llama3.2:** deterministic orchestrator and provider-scout assistant. It maintains/proposes deck cards but cannot activate credentials or sign up for accounts.
- **Primary Arcana:** major, configured providers. A card must be `ready` and pass a preflight to dispatch.
- **Minor Arcana:** staged or supplementary providers. They remain excluded until explicitly made `ready`.

## Warden Routing Rules

1. Dispatch is strictly sequential: one active candidate request at a time.
2. Cooldowns are per card. A rate-limit/error records a cooldown; cooling cards are skipped rather than retried through other accounts.
3. Only `ready` cards dispatch. `staged` cards require an explicit operator activation; `disabled` cards never dispatch.
4. Candidate output is collected before Codex aggregation. If Codex is unavailable, Tarot Router returns a structured partial result.
5. The provider-scout only reports missing credentials, endpoint health, and proposed staged cards; it never self-enrolls a provider.

## Component Files

- `deck.json` — persistent card state, cooldowns, and event log.
- `tarot_router.py` — CLI, routing engine, probes, and provider transports.
- `test_tarot_router.py` — deterministic routing/state tests.
- `README.md` — operating guide and safety boundary.

## Acceptance Tests

- standard-library import and config validation
- Primary/Minor card listing
- staged/disabled exclusion
- sequential plan ordering
- rate-limit cooldown and skip behavior
- local Ollama and NVIDIA preflight
- dry-run aggregation plan
