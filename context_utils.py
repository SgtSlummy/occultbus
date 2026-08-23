"""Token estimation and context window management for dynamic MOA routing."""
from __future__ import annotations

import hashlib
from typing import Any

# Provider-specific context limits (tokens)
CONTEXT_LIMITS: dict[str, int] = {
    "openai-codex": 1_000_000,
    "gpt-5": 1_000_000,
    "gpt-4": 8_192,
    "gpt-3.5-turbo": 16_384,
    "nemotron": 1_000_000,
    "nvidia": 1_000_000,
    "anthropic": 200_000,
    "gemini": 1_000_000,
    "nous": 64_000,
    "local": 16_384,
    "local-ollama": 4_096,
    "openrouter": 64_000,
    "deepseek": 64_000,
    "alibaba": 100_000,
    "kimi": 200_000,
    "zai": 100_000,
    "groq": 32_000,
    "huggingface": 32_000,
}

# Response token reserves
RESPONSE_RESERVES: dict[str, int] = {
    "final_aggregator": 8_192,
    "candidate": 4_096,
    "local_oss_specialist": 4_096,
    "openai_api_specialist": 4_096,
}


def estimate_tokens(text: str) -> int:
    """Fast token estimation using 4 chars/token heuristic."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def context_limit(card: dict[str, Any]) -> int:
    """Get provider context limit from card metadata or defaults."""
    if "context_window" in card:
        return int(card["context_window"])
    if "max_context_tokens" in card:
        return int(card["max_context_tokens"])
    
    provider = card.get("provider", "")
    return CONTEXT_LIMITS.get(provider, 16_384)


def response_reserve(card: dict[str, Any]) -> int:
    """Get token reserve for response generation."""
    role = card.get("role", "candidate")
    return RESPONSE_RESERVES.get(role, 4_096)


def dedupe_rag_items(items: list[dict[str, str]]) -> list[dict[str, str]]:
    """Remove near-duplicate RAG snippets by normalized excerpt."""
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    
    for item in items:
        excerpt = item.get("excerpt", "")
        norm = hashlib.md5(excerpt.lower().encode()).hexdigest()
        if norm not in seen:
            seen.add(norm)
            result.append(item)
    
    return result


def pack_rag_items(
    rag_items: list[dict[str, str]], 
    budget_tokens: int
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Pack RAG items into token budget using greedy selection."""
    if budget_tokens <= 0:
        return [], {"budget_tokens": 0, "used_tokens": 0, "selected": 0, "dropped": len(rag_items)}
    
    selected: list[dict[str, str]] = []
    used = 0
    dropped = 0
    
    # Sort by priority (visit_count, source diversity)
    scored = []
    for item in rag_items:
        excerpt = item.get("excerpt", "")
        cost = estimate_tokens(excerpt)
        priority = item.get("metadata", {}).get("visit_count", 0)
        source = item.get("source", "")
        scored.append((priority, source, item, cost))
    
    scored.sort(key=lambda x: (-x[0], x[1]))  # Highest priority first
    
    for _, _, item, cost in scored:
        if used + cost <= budget_tokens:
            selected.append(item)
            used += cost
        else:
            dropped += 1
    
    return selected, {
        "budget_tokens": budget_tokens,
        "used_tokens": used,
        "selected": len(selected),
        "dropped": dropped,
    }