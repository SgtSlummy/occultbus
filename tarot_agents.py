"""Dynamic RAG-based matching: Tarot cards are agents, Solomon's Keys are LLM handles."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import tarot_moa

ROOT = Path(os.environ.get("OCCULTBUS_HOME", str(Path(__file__).resolve().parent)))


def runtime_root() -> Path:
    candidate = Path(os.environ.get("OCCULTBUS_HOME", str(ROOT)))
    return candidate if (candidate / "tarot_agent_cards.json").is_file() else ROOT

KEY_CAPABILITIES = {
    "openai-codex": {"coding", "strategy", "synthesis", "reasoning", "analysis"},
    "nvidia": {"coding", "research", "reasoning", "performance"},
    "nous": {"creative", "coding", "reasoning", "planning"},
    "local-ollama": {"routing", "retrieval", "scouting", "analysis"},
    "openrouter": {"coding", "research", "reasoning"},
    "deepseek": {"analysis", "coding", "reasoning"},
    "gemini": {"multimodal", "research", "creative"},
    "zai": {"reasoning", "analysis", "forecasting"},
    "kimi": {"context", "writing", "retrieval"},
    "alibaba": {"coding", "creative", "design"},
    "xai": {"analysis", "reasoning", "research"},
    "minimax": {"creative", "planning", "coding"},
    "xiaomi": {"experiments", "coding", "learning"},
    "anthropic": {"policy", "review", "reasoning"},
    "openai": {"coding", "strategy", "synthesis"},
    "huggingface": {"open-models", "research", "integration"},
}


def load_cards() -> list[dict[str, Any]]:
    return json.loads((runtime_root() / "tarot_agent_cards.json").read_text(encoding="utf-8"))["cards"]


def verification_status() -> dict[str, str]:
    verification_path = runtime_root() / "provider_verification.json"
    if not verification_path.exists():
        return {}
    try:
        records = json.loads(verification_path.read_text(encoding="utf-8")).get("keys", [])
        return {record["key_handle"]: record["verification"] for record in records}
    except (json.JSONDecodeError, KeyError):
        return {}


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def task_capabilities(prompt: str) -> set[str]:
    tags = set(tarot_moa.task_tags(prompt))
    raw = words(prompt)
    aliases = {
        "coding": {"coding", "tools", "execution"}, "research": {"research", "retrieval"},
        "reasoning": {"reasoning", "analysis", "strategy"}, "creative": {"creative", "writing", "design"},
    }
    result = {
        value
        for tag in tags
        for value in aliases.get(tag, tarot_moa.DEFAULT_CAPABILITIES.get(tag, {tag}))
    }
    if raw & {"debug", "bug", "failure"}: result |= {"debugging", "analysis"}
    if raw & {"security", "privacy", "policy"}: result |= {"security", "privacy", "review"}
    if raw & {"architecture", "system"}: result |= {"architecture", "governance"}
    return result or {"reasoning"}


def score(capabilities: set[str], target: set[str]) -> int:
    return len(capabilities & target)


def dynamic_assignments(deck: dict[str, Any], prompt: str, keys: dict[str, Any], max_agents: int = 20) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    wanted = task_capabilities(prompt)
    verified = verification_status()
    now = time.time()
    cooldowns = deck.get("key_cooldowns", {})
    reserve = deck.get("agents", {}).get("reserve_aggregator_key", "key-codex-oauth")
    handles = [handle for handle in keys["handles"] if verified.get(handle["id"]) == "verified" and float(cooldowns.get(handle["id"], 0)) <= now]
    usable = [handle for handle in handles if handle["id"] != reserve]
    cards = load_cards()
    aggregator_card = max(cards, key=lambda card: score(set(card["capabilities"]), {"strategy", "synthesis", "reasoning"}))
    ranked_cards = sorted([card for card in cards if card["id"] != aggregator_card["id"]], key=lambda card: (-score(set(card["capabilities"]), wanted), card["id"]))
    assignments = []
    remaining = list(usable)
    for card in ranked_cards:
        if len(assignments) >= min(max_agents, len(usable)) or not remaining:
            break
        key = max(remaining, key=lambda item: (score(KEY_CAPABILITIES.get(item["llm"]["provider"], {"reasoning"}), set(card["capabilities"]) | wanted), item["id"]))
        remaining.remove(key)
        assignments.append({
            "agent_card": card["id"], "agent_title": card["title"], "agent_role": card["role"],
            "llm_key": key["id"], "provider": key["llm"]["provider"], "model": key["llm"]["model"],
            "tarot_llm_card": key["llm"].get("tarot_llm_card"),
        })
    aggregator_key = next((handle for handle in handles if handle["id"] == reserve), None)
    aggregator = None if not aggregator_key else {
        "agent_card": aggregator_card["id"], "agent_title": aggregator_card["title"], "agent_role": aggregator_card["role"],
        "llm_key": aggregator_key["id"], "provider": aggregator_key["llm"]["provider"], "model": aggregator_key["llm"]["model"],
        "tarot_llm_card": aggregator_key["llm"].get("tarot_llm_card"),
    }
    return assignments, handles, aggregator


def plan(deck: dict[str, Any], prompt: str, rag_items: list[dict[str, str]], keys: dict[str, Any], max_agents: int = 20) -> dict[str, Any]:
    assignments, verified_handles, aggregator = dynamic_assignments(deck, prompt, keys, max_agents)
    return {
        "occult_bus": "OccultBus",
        "mode": "dynamic-rag-card-key-match",
        "identity_rule": deck.get("agents", {}).get("identity_rule"),
        "task_capabilities": sorted(task_capabilities(prompt)),
        "rag": {"snippets": len(rag_items), "characters": sum(len(item["excerpt"]) for item in rag_items)},
        "available_verified_llm_keys": [handle["id"] for handle in verified_handles],
        "dynamic_assignments": assignments,
        "aggregator": aggregator,
        "max_parallel_specialists": min(int(deck.get("agents", {}).get("max_parallel_specialists", 20)), max_agents),
        "unverified_keys_excluded": len(keys["handles"]) - len(verified_handles),
    }


def registry(deck: dict[str, Any], keys: dict[str, Any]) -> dict[str, Any]:
    return {"tarot_agent_cards": load_cards(), "solomon_llm_keys": [{"id": handle["id"], "provider": handle["llm"]["provider"], "model": handle["llm"]["model"], "tarot_llm_card": handle["llm"].get("tarot_llm_card"), "state": handle["state"]} for handle in keys["handles"]], "identity_rule": deck.get("agents", {}).get("identity_rule")}
