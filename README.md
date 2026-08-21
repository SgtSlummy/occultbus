# OccultBus

OccultBus is a local, context-aware multi-agent application. It dynamically matches **Tarot agent cards** (personas) to **Solomon’s Keys** (LLM/provider handles) through a bounded local RAG engine and provider-verification state.

## Architecture

- Tarot Router — routing engine
- OccultBus — dynamic card/key integration layer
- Tarot cards — agent personas, not models
- Solomon’s Keys — secret-safe LLM/provider handles, not agent identities
- Local RAG — SQLite FTS5 retrieval with bounded excerpts
- Codex — default final aggregation key when verified

No Tarot card is permanently married to a key. OccultBus selects combinations per task, excludes unverified provider routes, and does not store or expose credential values.

## Install

```bash
python -m pip install .
# Optional: MCP server support
python -m pip install '.[mcp]'
```

## Quick start

```bash
# First run copies application templates into ~/.occultbus by default
occultbus agents --registry
occultbus rag index knowledge
occultbus agents --prompt "Review a Python security feature"
occultbus route --prompt "Review a Python security feature" --execute --max-agents 20
```

Use a named state directory when desired:

```bash
occultbus --home C:/Users/you/OccultBus-State agents --registry
```

## Desktop application and local API

```bash
# Desktop UI (provider references only; no API-key input field)
occultbus-gui

# Local OpenAI-compatible gateway
occultbus-api --home ~/.occultbus --host 127.0.0.1 --port 8787
```

The desktop UI has Dashboard, Providers, Tarot Agents, and Route Planner tabs. The Providers tab adds only a provider ID, model, adapter, and environment-variable reference; it never stores a credential value.

The local API creates an `occultbus_api_key.txt` only in the application state directory. Configure Hermes or another OpenAI-compatible client with that local key via an environment variable, not a Git-tracked config value. The included `hermes_plugin/model-providers/occultbus/` template registers a local provider profile for Hermes installations.

## Development

```bash
python -m unittest -v
python tarot_router.py validate
python verify_providers.py
```

## Security

Solomon’s Keys are reference-only records. Do not commit `.env` files, API keys, OAuth exports, generated runtime verification output, or local RAG databases. See SECURITY.md.

## Status

The repository ships a 20-card starter agent deck and 20 LLM/provider-handle templates. Only independently verified keys participate in live routing.
