"""Compile all Tarot-agent × Solomon-LLM-key combinations into routing hypotheses.

Scores are deterministic capability-fit hypotheses, not claims of benchmark superiority.
"""
import csv
import json
from pathlib import Path

import tarot_agents

ROOT = Path(__file__).resolve().parent
TASKS = {
    "coding": {"coding", "tools", "execution", "debugging"},
    "research": {"research", "retrieval", "analysis", "reasoning"},
    "security": {"security", "privacy", "review", "analysis"},
    "architecture": {"architecture", "governance", "strategy", "reasoning"},
    "creative": {"creative", "writing", "design", "communication"},
    "debugging": {"debugging", "analysis", "coding", "risk"},
    "product": {"product", "design", "planning", "communication"},
    "retrieval": {"retrieval", "context", "research", "writing"},
}


def score(card, key, wanted):
    card_hits = sorted(set(card["capabilities"]) & wanted)
    key_caps = tarot_agents.KEY_CAPABILITIES.get(key["llm"]["provider"], {"reasoning"})
    key_hits = sorted(key_caps & wanted)
    # Card role fit matters most; verified status is reported separately, not inflated into quality.
    return 3 * len(card_hits) + 2 * len(key_hits), card_hits, key_hits


def main():
    cards = tarot_agents.load_cards()
    keys = json.loads((ROOT / "solomons_keys.json").read_text(encoding="utf-8"))["handles"]
    verification = tarot_agents.verification_status()
    rows = []
    for card in cards:
        for key in keys:
            record = {
                "card_id": card["id"], "card": card["title"], "card_role": card["role"],
                "key": key["id"], "provider": key["llm"]["provider"], "model": key["llm"]["model"],
                "verification": verification.get(key["id"], "unverified"),
            }
            for name, wanted in TASKS.items():
                value, _, _ = score(card, key, wanted)
                record[name + "_score"] = value
            rows.append(record)
    assert len(rows) == 400

    with (ROOT / "combination_matrix.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

    summary = {"total_combinations": len(rows), "verified_keys": sum(v == "verified" for v in verification.values()), "tasks": {}}
    lines = ["# Tarot Router Combination Analysis", "", "Capability-fit hypotheses generated from 20 Tarot agent cards × 20 Solomon LLM keys = **400 pairings**.", "", "Verified keys are currently runnable; candidate keys require their own credential/model verification. Scores are deterministic routing hints, not benchmark claims.", ""]
    for task, wanted in TASKS.items():
        ranked = []
        for row in rows:
            value, card_hits, key_hits = score(next(c for c in cards if c["id"] == row["card_id"]), next(k for k in keys if k["id"] == row["key"]), wanted)
            enriched = dict(row, score=value, card_hits=card_hits, key_hits=key_hits)
            ranked.append(enriched)
        ranked.sort(key=lambda item: (-item["score"], item["card"], item["key"]))
        verified = [item for item in ranked if item["verification"] == "verified"][:5]
        candidate = [item for item in ranked if item["verification"] != "verified"][:5]
        operational = []
        used_cards, used_keys = set(), {"key-codex-oauth"}
        for item in ranked:
            if item["verification"] != "verified" or item["key"] in used_keys or item["card_id"] in used_cards:
                continue
            operational.append(item)
            used_keys.add(item["key"]); used_cards.add(item["card_id"])
            if len(operational) == 3:
                break
        summary["tasks"][task] = {"verified_top": verified, "candidate_top": candidate, "operational_specialists": operational, "aggregator": "key-codex-oauth"}
        lines += [f"## {task.title()}", "", "### Best currently verified combinations"]
        for item in verified:
            lines.append(f"- **{item['card']}** ({item['card_role']}) → **{item['key']}** / `{item['model']}` via {item['provider']} — score {item['score']} (card: {', '.join(item['card_hits']) or 'none'}; LLM: {', '.join(item['key_hits']) or 'none'})")
        lines += ["", "### Suggested live team — Codex reserved for final aggregation"]
        for item in operational:
            lines.append(f"- **{item['card']}** → **{item['key']}** / `{item['model']}` via {item['provider']} — score {item['score']}")
        lines += ["- Final aggregation: **The High Priestess** → **key-codex-oauth** / `gpt-5.6-terra`", "", "### Highest-scoring candidate combinations — not runnable yet"]
        for item in candidate:
            lines.append(f"- {item['card']} → {item['key']} / `{item['model']}` via {item['provider']} — score {item['score']}")
        lines.append("")
    (ROOT / "combination_analysis.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (ROOT / "COMBINATION_ANALYSIS.md").write_text("\n".join(lines), encoding="utf-8")
    print("COMBINATIONS=" + str(len(rows)))
    print("TASK_PROFILES=" + str(len(TASKS)))
    print("VERIFIED_KEYS=" + str(summary["verified_keys"]))

if __name__ == "__main__":
    main()
