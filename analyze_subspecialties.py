"""Generate dynamic Tarot teams for focused sub-specialties."""
import json
from pathlib import Path

import tarot_agents

ROOT = Path(__file__).resolve().parent
SUBSPECIALTIES = {
    "python_backend": {"coding", "architecture", "debugging", "tools"},
    "frontend_ui": {"coding", "design", "product", "creative"},
    "api_integration": {"coding", "integration", "architecture", "tools"},
    "testing_qa": {"coding", "debugging", "review", "verification"},
    "code_review": {"review", "policy", "security", "reasoning"},
    "security_audit": {"security", "privacy", "review", "analysis"},
    "incident_response": {"risk", "debugging", "execution", "analysis"},
    "performance": {"performance", "coding", "analysis", "debugging"},
    "devops_reliability": {"execution", "architecture", "risk", "governance"},
    "data_analysis": {"analysis", "research", "reasoning", "retrieval"},
    "rag_retrieval": {"retrieval", "context", "research", "writing"},
    "ml_ai": {"research", "experiments", "coding", "analysis"},
    "literature_research": {"research", "retrieval", "reasoning", "writing"},
    "product_strategy": {"product", "planning", "strategy", "communication"},
    "ux_content": {"design", "creative", "communication", "writing"},
    "marketing_campaign": {"creative", "writing", "research", "communication"},
    "documentation": {"writing", "retrieval", "context", "review"},
    "brainstorming": {"creative", "planning", "research", "strategy"},
    "compliance_policy": {"policy", "review", "governance", "privacy"},
    "provider_verification": {"verification", "catalog", "governance", "security"},
}


def main():
    deck = json.loads((ROOT / "deck.json").read_text(encoding="utf-8"))
    keys = json.loads((ROOT / "solomons_keys.json").read_text(encoding="utf-8"))
    cards = tarot_agents.load_cards()
    verified = tarot_agents.verification_status()
    key_map = {key["id"]: key for key in keys["handles"]}
    available = [key for key in keys["handles"] if verified.get(key["id"]) == "verified"]
    reserve = deck["agents"]["reserve_aggregator_key"]
    specialists = [key for key in available if key["id"] != reserve]
    aggregator_key = key_map[reserve]
    high_priestess = next(card for card in cards if card["id"] == "card-high-priestess")
    output = {"subspecialties": {}, "verified_keys": [key["id"] for key in available]}
    lines = ["# Tarot Router Sub-specialty Teams", "", "Each team is a dynamic hypothesis using only currently verified keys. Codex is reserved for High Priestess aggregation.", ""]
    for name, wanted in SUBSPECIALTIES.items():
        remaining_cards = [card for card in cards if card["id"] != high_priestess["id"]]
        remaining_keys = list(specialists)
        team = []
        while remaining_cards and remaining_keys and len(team) < 3:
            best = max(
                ((len(set(card["capabilities"]) & wanted) * 3 + len(tarot_agents.KEY_CAPABILITIES.get(key["llm"]["provider"], {"reasoning"}) & wanted) * 2, card, key)
                 for card in remaining_cards for key in remaining_keys),
                key=lambda item: (item[0], item[1]["id"], item[2]["id"]),
            )
            score, card, key = best
            team.append({"card": card["title"], "card_id": card["id"], "role": card["role"], "key": key["id"], "provider": key["llm"]["provider"], "model": key["llm"]["model"], "score": score})
            remaining_cards.remove(card); remaining_keys.remove(key)
        output["subspecialties"][name] = {"specialists": team, "aggregator": {"card": high_priestess["title"], "key": reserve, "provider": aggregator_key["llm"]["provider"], "model": aggregator_key["llm"]["model"]}}
        lines += [f"## {name.replace('_', ' ').title()}", ""]
        for item in team:
            lines.append(f"- **{item['card']}** ({item['role']}) → **{item['key']}** / `{item['model']}` via {item['provider']} — fit {item['score']}")
        lines += [f"- Aggregate: **{high_priestess['title']}** → **{reserve}** / `{aggregator_key['llm']['model']}`", ""]
    (ROOT / "subspecialty_teams.json").write_text(json.dumps(output, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ROOT / "SUBSPECIALTY_TEAMS.md").write_text("\n".join(lines), encoding="utf-8")
    print("SUBSPECIALTIES=" + str(len(SUBSPECIALTIES)))
    print("TEAMS=" + str(len(output["subspecialties"])))
    print("VERIFIED_SPECIALIST_KEYS=" + str(len(specialists)))

if __name__ == "__main__":
    main()
