"""Context-aware Mixture-of-Agents selection for Tarot Router."""
from __future__ import annotations

import re
import time
from typing import Any

TASK_CAPABILITIES = {
    "coding": {"code", "bug", "test", "python", "repo", "implement", "compile", "refactor"},
    "research": {"research", "source", "compare", "market", "paper", "find", "api"},
    "reasoning": {"analyze", "reason", "plan", "debug", "architecture", "decision"},
    "creative": {"write", "story", "campaign", "design", "brief", "copy"},
    "local": {"coding", "reasoning", "drafting", "local", "offline"},
    "openai": {"coding", "reasoning", "aggregation"},
    "opencode-zen": {"coding", "reasoning", "catalog"},
    "openrouter": {"reasoning", "research", "model-broker"},
    "groq": {"fast", "coding", "reasoning"},
}

DEFAULT_CAPABILITIES = {
    "nvidia": {"coding", "reasoning", "research"},
    "nous": {"coding", "reasoning", "creative"},
    "openai-codex": {"coding", "reasoning", "aggregation"},
    "local-ollama": {"routing", "retrieval", "scouting"},
    "local": {"coding", "reasoning", "drafting", "local", "offline"},
    "openai": {"coding", "reasoning", "aggregation"},
    "opencode-zen": {"coding", "reasoning", "catalog"},
    "openrouter": {"reasoning", "research", "model-broker"},
    "groq": {"fast", "coding", "reasoning"},
}


def task_tags(prompt: str) -> list[str]:
    words = set(re.findall(r"[a-z0-9]+", prompt.lower()))
    tags = [tag for tag, hints in TASK_CAPABILITIES.items() if words & hints]
    return tags or ["reasoning"]


def provider_compatibility(card: dict, task_tags: set[str], prefer_local: bool = False) -> float:
    """Calculate compatibility score for a card based on capabilities and provider type."""
    caps = set(card.get("capabilities", []))
    base_score = len(task_tags & caps)

    # Boost offline/local providers for sensitive tasks
    if "offline" in caps and "offline" in task_tags:
        base_score += 0.5
    if "local" in caps and "sensitive" in task_tags:
        base_score += 0.3

    # Prefer local for cost-effective tasks
    if prefer_local and card.get("provider") == "local":
        base_score += 0.2

    return base_score


def is_ready(card: dict[str, Any], now: float) -> bool:
    return card.get("state") == "ready" and float(card.get("cooldown_until", 0)) <= now


def has_capabilities(card: dict[str, Any], required: set[str]) -> bool:
    return bool(required & set(card.get("capabilities", [])))


def capabilities(card: dict[str, Any]) -> set[str]:
    return set(card.get("capabilities", DEFAULT_CAPABILITIES.get(card.get("provider"), {"general"})))


def select_cards(deck: dict[str, Any], prompt: str, max_candidates: int = 3, now: float | None = None) -> list[dict[str, Any]]:
    now = time.time() if now is None else now
    tags = set(task_tags(prompt))
    aggregate = deck["routing"]["aggregator_card"]
    seeker = deck["routing"]["orchestrator_card"]
    candidates = []
    for card in deck["cards"]:
        if card["id"] in {aggregate, seeker} or card.get("role") != "candidate" or not is_ready(card, now):
            continue
        score = len(tags & capabilities(card))
        candidates.append((score, card["id"], card))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    return [item[2] for item in candidates[:max_candidates]]


def plan(deck: dict[str, Any], prompt: str, rag_items: list[dict[str, str]]) -> dict[str, Any]:
    selected = select_cards(deck, prompt, int(deck.get("moa", {}).get("max_candidates", 3)))
    return {
        "mode": "context-aware-moa",
        "task_tags": task_tags(prompt),
        "rag": {"snippets": len(rag_items), "characters": sum(len(item["excerpt"]) for item in rag_items)},
        "orchestrator": deck["routing"]["orchestrator_card"],
        "specialists": [card["id"] for card in selected],
        "aggregator": deck["routing"]["aggregator_card"],
        "dispatch": "parallel-ready-specialists",
        "selection_reason": "ready cards ranked by task-capability overlap; staged and cooling cards excluded",
    }
