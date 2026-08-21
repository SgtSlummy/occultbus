"""Solomon's Keys: credential-reference safety layer for Tarot Router.

It intentionally stores references and authorization state only. No function
returns, logs, serializes, or copies raw credential values.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def public_status(manifest: dict[str, Any], env: dict[str, str]) -> list[dict[str, Any]]:
    result = []
    for item in manifest.get("handles", []):
        ref = item.get("env_reference")
        available = True if not ref else bool(env.get(ref))
        result.append({
            "id": item["id"], "provider": item["provider"], "state": item["state"],
            "authorization": item["authorization"], "reference_configured": available,
            "scope": item.get("scope", []),
        })
    return result


def handle_for_card(manifest: dict[str, Any], card_id: str, provider: str) -> str | None:
    for item in manifest.get("handles", []):
        if item.get("provider") == provider and card_id in item.get("scope", []):
            return item["id"]
        if card_id.startswith("zen-") and "zen-*" in item.get("scope", []):
            return item["id"]
    return None
