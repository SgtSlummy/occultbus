#!/usr/bin/env python3
"""MCP bridge exposing the shared Tarot Router deck to every Hermes profile."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
import mcp.types as types

ROOT = Path(os.environ.get("OCCULTBUS_HOME", str(Path(__file__).resolve().parent)))
sys.path.insert(0, str(ROOT))
import tarot_router as router

DECK_PATH = ROOT / "deck.json"
RAG_DB = ROOT / "rag.sqlite3"
KEYS_PATH = ROOT / "solomons_keys.json"
WARDEN_ENV = Path(os.environ.get("OCCULTBUS_ENV_PATH", str(ROOT / ".env")))


def text_result(payload: Any, error: bool = False) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(text=json.dumps(payload, indent=2))], isError=error)


def tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="tarot_router_plan",
            description=(
                "Mandatory first step before proposing multi-provider, delegated, or provider-changing work. "
                "Returns Tarot Router's baseline card eligibility plan. It never dispatches providers, "
                "creates accounts, or bypasses rate limits."
            ),
            inputSchema={"type": "object", "properties": {"prompt": {"type": "string", "description": "Task to route"}}, "required": ["prompt"]},
        ),
        types.Tool(
            name="tarot_router_moa_plan",
            description=(
                "Context-aware MoA plan. Retrieves a bounded local RAG context, scores ready specialist cards by task fit, "
                "and returns the bounded-parallel specialist-to-Codex route. Read-only: it does not dispatch models."
            ),
            inputSchema={"type": "object", "properties": {"prompt": {"type": "string"}, "budget": {"type": "integer", "minimum": 256, "maximum": 8000}}, "required": ["prompt"]},
        ),
        types.Tool(
            name="tarot_router_rag_query",
            description="Query Tarot Router's local SQLite FTS5 index. Returns only bounded relevant excerpts and source names to reduce prompt-context usage. Read-only.",
            inputSchema={"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 10}, "budget": {"type": "integer", "minimum": 256, "maximum": 8000}}, "required": ["query"]},
        ),
        types.Tool(
            name="tarot_router_agents_plan",
            description="Multi-agent Tarot plan paired with Solomon's Keys references. Returns Seeker, ready specialist, and Codex stages plus bounded parallelism. Never returns secret values or dispatches models.",
            inputSchema={"type": "object", "properties": {"prompt": {"type": "string"}, "budget": {"type": "integer", "minimum": 256, "maximum": 8000}}, "required": ["prompt"]},
        ),
        types.Tool(
            name="tarot_router_keys_status",
            description="Read Solomon's Keys provider authorization references and readiness without exposing, copying, or returning credential values. Read-only.",
            inputSchema={"type": "object", "properties": {}},
        ),
        types.Tool(
            name="tarot_router_status",
            description="Read the shared Tarot Router deck: provider cards, states, cooldowns, and current roles. Read-only.",
            inputSchema={"type": "object", "properties": {}},
        ),
        types.Tool(
            name="tarot_router_scout",
            description=(
                "Read-only local provider health scout. Checks the local Ollama Seeker and NVIDIA catalog, then reports "
                "which staged cards need an operator-provided credential or direct verification. Never signs up for providers."
            ),
            inputSchema={"type": "object", "properties": {}},
        ),
        types.Tool(
            name="tarot_router_propose_card",
            description=(
                "Creates no account and changes no active routing. Returns a safe staged-card proposal template for a provider "
                "the operator may later add with an explicitly supplied, permitted credential."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "provider": {"type": "string"}, "model": {"type": "string"},
                    "required_env": {"type": "string", "description": "Credential variable name, if any"},
                },
                "required": ["provider", "model"],
            },
        ),
    ]


async def on_list_tools(_: Any, __: Any) -> types.ListToolsResult:
    return types.ListToolsResult(tools=tools())


async def on_call_tool(_: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
    arguments = params.arguments or {}
    try:
        deck = router.load_deck(DECK_PATH)
        if params.name == "tarot_router_plan":
            prompt = str(arguments.get("prompt", "")).strip()
            if not prompt:
                return text_result({"error": "prompt is required"}, True)
            return text_result({"mode": "dry-run", "task": prompt, "sequential_plan": router.plan(deck)})
        if params.name == "tarot_router_moa_plan":
            prompt = str(arguments.get("prompt", "")).strip()
            if not prompt:
                return text_result({"error": "prompt is required"}, True)
            budget = min(max(int(arguments.get("budget", 3200)), 256), 8000)
            items = router.tarot_rag.retrieve(RAG_DB, prompt, limit=5, char_budget=budget)
            return text_result(router.tarot_moa.plan(deck, prompt, items))
        if params.name == "tarot_router_rag_query":
            query = str(arguments.get("query", "")).strip()
            if not query:
                return text_result({"error": "query is required"}, True)
            limit = min(max(int(arguments.get("limit", 5)), 1), 10)
            budget = min(max(int(arguments.get("budget", 3200)), 256), 8000)
            return text_result({"snippets": router.tarot_rag.retrieve(RAG_DB, query, limit=limit, char_budget=budget), "stats": router.tarot_rag.stats(RAG_DB)})
        if params.name == "tarot_router_agents_plan":
            prompt = str(arguments.get("prompt", "")).strip()
            if not prompt:
                return text_result({"error": "prompt is required"}, True)
            budget = min(max(int(arguments.get("budget", 3200)), 256), 8000)
            items = router.tarot_rag.retrieve(RAG_DB, prompt, limit=5, char_budget=budget)
            keys = router.solomons_keys.load(KEYS_PATH)
            return text_result(router.tarot_agents.plan(deck, prompt, items, keys))
        if params.name == "tarot_router_keys_status":
            keys = router.solomons_keys.load(KEYS_PATH)
            return text_result({"component": "Solomon's Keys", "handles": router.solomons_keys.public_status(keys, router.parse_env(WARDEN_ENV))})
        if params.name == "tarot_router_status":
            return text_result({"component": deck.get("component"), "routing": deck.get("routing"), "cards": deck.get("cards")})
        if params.name == "tarot_router_scout":
            return text_result({"scout": router.scout(deck, router.parse_env(WARDEN_ENV))})
        if params.name == "tarot_router_propose_card":
            provider = str(arguments.get("provider", "")).strip()
            model = str(arguments.get("model", "")).strip()
            required_env = str(arguments.get("required_env", "")).strip()
            if not provider or not model:
                return text_result({"error": "provider and model are required"}, True)
            card_id = "proposal-" + provider.lower().replace(" ", "-").replace("/", "-")
            return text_result({
                "proposal_only": True,
                "card": {
                    "id": card_id, "arcana": "minor", "provider": provider, "model": model,
                    "role": "candidate", "state": "staged", "required_env": [required_env] if required_env else [],
                },
                "operator_next_step": "Review the provider's terms and add the card with Tarot Router's local CLI; no account or credential was created.",
            })
        return text_result({"error": f"unknown tool {params.name}"}, True)
    except Exception as exc:
        return text_result({"error": type(exc).__name__, "detail": str(exc)[:240]}, True)


async def serve() -> None:
    server = Server(
        "tarot-router",
        version="1.2.0",
        description="Shared context-aware multi-agent provider deck with local RAG and Solomon's Keys references.",
        instructions="Call tarot_router_agents_plan before multi-provider agent work. Use local RAG excerpts, provider-bound key references, and staged-card approval; never handle raw secret values.",
        on_list_tools=on_list_tools,
        on_call_tool=on_call_tool,
    )
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main() -> int:
    asyncio.run(serve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
