"""Compile the persistent Tarot Router deck into a human-readable catalog."""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DECK = ROOT / "deck.json"
OUT = ROOT / "CATALOG.md"


def main():
    deck = json.loads(DECK.read_text(encoding="utf-8"))
    groups = defaultdict(list)
    for card in deck["cards"]:
        groups[(card["arcana"], card["provider"], card["state"])].append(card)

    lines = [
        "# Tarot Router Compiled Catalog",
        "",
        f"Total cards: **{len(deck['cards'])}**",
        "",
        "This catalog is generated from `deck.json`. A staged card is metadata only: it is not an active provider route and does not imply free access.",
        "",
    ]
    for (arcana, provider, state), cards in sorted(groups.items()):
        lines.extend([f"## {arcana.title()} Arcana · {provider} · {state}", ""])
        for card in sorted(cards, key=lambda item: item["title"].lower()):
            model = card.get("display_name", card["model"])
            lines.append(f"- **{card['title']}** — `{model}` ({card['id']})")
        lines.append("")
    lines.extend([
        "## Routing Invariant",
        "",
        "Tarot Router dispatches only ready cards, one at a time, respects per-card cooldowns, and never performs account creation, credential harvesting, billing changes, or rate-limit bypass.",
        "",
    ])
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"CATALOG_WRITTEN={OUT}")
    print(f"CATALOG_CARDS={len(deck['cards'])}")

if __name__ == "__main__":
    main()
