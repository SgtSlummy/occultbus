#!/usr/bin/env python3
"""Tarot Router: Warden-designed provider deck with bounded parallel specialists."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import solomons_keys
import tarot_agents
import tarot_moa
import tarot_rag

ROOT = Path(os.environ.get("OCCULTBUS_HOME", str(Path(__file__).resolve().parent)))
DEFAULT_DECK = ROOT / "deck.json"
DEFAULT_RAG_DB = ROOT / "rag.sqlite3"
DEFAULT_KEYS = ROOT / "solomons_keys.json"
VALID_STATES = {"ready", "staged", "disabled"}


def load_deck(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_deck(path: Path, deck: dict[str, Any]) -> None:
    deck["updated_at"] = int(time.time())
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".deck-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(deck, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(name, path)
    except Exception:
        Path(name).unlink(missing_ok=True)
        raise


def cards(deck: dict[str, Any]) -> list[dict[str, Any]]:
    return deck.setdefault("cards", [])


def card_by_id(deck: dict[str, Any], card_id: str) -> dict[str, Any]:
    for card in cards(deck):
        if card["id"] == card_id:
            return card
    raise ValueError(f"unknown card: {card_id}")


def validate(deck: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    aggregators = 0
    for card in cards(deck):
        card_id = card.get("id")
        if not card_id or card_id in seen:
            errors.append(f"duplicate/missing card id: {card_id!r}")
        seen.add(card_id)
        if card.get("state") not in VALID_STATES:
            errors.append(f"{card_id}: invalid state {card.get('state')!r}")
        if not card.get("provider") or not card.get("model"):
            errors.append(f"{card_id}: provider and model are required")
        if card.get("role") == "final_aggregator":
            aggregators += 1
    configured = deck.get("routing", {}).get("aggregator_card")
    if aggregators != 1:
        errors.append("deck must contain exactly one final aggregator")
    if configured and configured not in seen:
        errors.append("routing.aggregator_card is not a known card")
    return errors


def parse_env(path: Path | None) -> dict[str, str]:
    values = dict(os.environ)
    if not path or not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def eligible(card: dict[str, Any], now: float) -> tuple[bool, str]:
    if card.get("state") != "ready":
        return False, card.get("state", "unknown")
    if float(card.get("cooldown_until", 0)) > now:
        return False, "cooling"
    return True, "ready"


def plan(deck: dict[str, Any], now: float | None = None) -> list[dict[str, Any]]:
    now = time.time() if now is None else now
    seeker = card_by_id(deck, deck["routing"]["orchestrator_card"])
    aggregator = card_by_id(deck, deck["routing"]["aggregator_card"])
    sequence: list[dict[str, Any]] = []
    ok, reason = eligible(seeker, now)
    if ok:
        sequence.append({"phase": "preflight", "card": seeker["id"], "reason": "local deck health and provider scouting"})
    else:
        sequence.append({"phase": "preflight", "card": seeker["id"], "skip": reason})
    for card in cards(deck):
        if card["id"] in {seeker["id"], aggregator["id"]} or card.get("role") != "candidate":
            continue
        ok, reason = eligible(card, now)
        entry = {"phase": "candidate", "card": card["id"]}
        entry["reason" if ok else "skip"] = "ready; dispatch after prior card finishes" if ok else reason
        sequence.append(entry)
    ok, reason = eligible(aggregator, now)
    entry = {"phase": "aggregate", "card": aggregator["id"]}
    entry["reason" if ok else "skip"] = "final synthesis after sequential candidates" if ok else reason
    sequence.append(entry)
    return sequence


def log_event(deck: dict[str, Any], kind: str, card: str, detail: str) -> None:
    events = deck.setdefault("events", [])
    events.append({"at": int(time.time()), "kind": kind, "card": card, "detail": detail})
    del events[:-100]


def cooldown(deck: dict[str, Any], card_id: str, seconds: int, reason: str) -> None:
    card = card_by_id(deck, card_id)
    card["cooldown_until"] = int(time.time()) + seconds
    log_event(deck, "cooldown", card_id, reason)


def cooldown_key(deck: dict[str, Any], key_handle: str, seconds: int, reason: str) -> None:
    """Persist a provider-key cooldown so dynamic matching cannot immediately retry it."""
    cooldowns = deck.setdefault("key_cooldowns", {})
    cooldowns[key_handle] = int(time.time()) + seconds
    log_event(deck, "key_cooldown", key_handle, reason)


def http_json(url: str, headers: dict[str, str] | None = None, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, headers=headers or {})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.status, json.load(response)


def scout(deck: dict[str, Any], env: dict[str, str]) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    for card in cards(deck):
        if card["id"] == "seeker-ollama":
            try:
                status, body = http_json(card.get("endpoint", "http://127.0.0.1:11434") + "/api/tags")
                names = {m.get("name") for m in body.get("models", [])}
                result = "ready" if status == 200 and card["model"] in names else "unavailable"
                results.append({"card": card["id"], "result": result, "detail": "local model discovered" if result == "ready" else "model missing"})
            except Exception as exc:
                results.append({"card": card["id"], "result": "unavailable", "detail": type(exc).__name__})
        elif card["provider"] == "nvidia":
            key = env.get("NVIDIA_API_KEY", "")
            if not key:
                results.append({"card": card["id"], "result": "missing_credential", "detail": "NVIDIA_API_KEY"})
                continue
            try:
                status, body = http_json("https://integrate.api.nvidia.com/v1/models", {"Authorization": "Bearer " + key})
                models = {m.get("id") for m in body.get("data", [])}
                result = "ready" if status == 200 and card["model"] in models else "unavailable"
                results.append({"card": card["id"], "result": result, "detail": "verified catalog" if result == "ready" else "model absent"})
            except urllib.error.HTTPError as exc:
                results.append({"card": card["id"], "result": "unavailable", "detail": f"HTTP {exc.code}"})
            except Exception as exc:
                results.append({"card": card["id"], "result": "unavailable", "detail": type(exc).__name__})
        elif card.get("state") == "staged":
            required = ",".join(card.get("required_env", [])) or "operator verification"
            results.append({"card": card["id"], "result": "staged", "detail": required})
    return results


def call_ollama(card: dict[str, Any], prompt: str) -> str:
    _, body = http_json(card.get("endpoint", "http://127.0.0.1:11434") + "/api/chat", {"Content-Type": "application/json"}, {
        "model": card["model"], "messages": [{"role": "user", "content": prompt}], "stream": False, "think": False,
    })
    return body.get("message", {}).get("content", "").strip()


def call_nvidia(card: dict[str, Any], prompt: str, env: dict[str, str]) -> str:
    key = env.get("NVIDIA_API_KEY")
    if not key:
        raise RuntimeError("NVIDIA_API_KEY is unavailable")
    _, body = http_json("https://integrate.api.nvidia.com/v1/chat/completions", {
        "Authorization": "Bearer " + key, "Content-Type": "application/json",
    }, {"model": card["model"], "messages": [{"role": "user", "content": prompt}], "max_tokens": 512, "temperature": 0.2})
    return body["choices"][0]["message"]["content"].strip()


def call_hermes_candidate(card: dict[str, Any], prompt: str) -> str:
    """Run an explicitly verified Hermes-backed specialist in its own process."""
    command = ["hermes", "--profile", card.get("profile", "warden"), "chat", "-Q", "-q", prompt, "-m", card["model"], "--provider", card["provider"], "--reasoning", "none", "--toolsets", "safe", "--max-turns", "3"]
    result = subprocess.run(command, text=True, capture_output=True, timeout=240, check=False)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-500:])
    return result.stdout.strip()


def call_codex(card: dict[str, Any], prompt: str) -> str:
    command = ["hermes", "--profile", card.get("profile", "warden"), "chat", "-Q", "-q", prompt, "-m", card["model"], "--provider", "openai-codex", "--reasoning", "none", "--toolsets", "safe", "--max-turns", "3"]
    result = subprocess.run(command, text=True, capture_output=True, timeout=240, check=False)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout)[-500:])
    return result.stdout.strip()


def build_contextual_prompt(prompt: str, rag_items: list[dict[str, str]]) -> str:
    """Add only bounded retrieved evidence, never the whole indexed corpus."""
    context = tarot_rag.format_context(rag_items)
    if not context:
        return prompt
    return f"Task:\n{prompt}\n\nRelevant local context (use only when applicable):\n{context}"


def execute(deck: dict[str, Any], prompt: str, env: dict[str, str], deck_path: Path, rag_items: list[dict[str, str]] | None = None, max_agents: int = 20, keys_path: Path = DEFAULT_KEYS) -> dict[str, Any]:
    """Run RAG-selected Tarot agent cards against dynamically chosen LLM keys."""
    rag_items = rag_items or []
    contextual_prompt = build_contextual_prompt(prompt, rag_items)
    keys = solomons_keys.load(keys_path)
    agent_plan = tarot_agents.plan(deck, prompt, rag_items, keys, max_agents=max_agents)
    assignments = agent_plan["dynamic_assignments"]
    reports: list[dict[str, str]] = []
    card_lookup = {card["id"]: card for card in deck["cards"]}

    def run_assignment(assignment: dict[str, Any]) -> str:
        provider = assignment["provider"]
        virtual = {"provider": provider, "model": assignment["model"], "profile": "warden"}
        llm_card = card_lookup.get(assignment.get("tarot_llm_card"), {})
        if provider == "local-ollama":
            virtual["endpoint"] = llm_card.get("endpoint", "http://127.0.0.1:11434")
            return call_ollama(virtual, f"You are {assignment['agent_title']}, a Tarot agent. {assignment['agent_role']}.\n{contextual_prompt}")
        if provider == "nvidia":
            return call_nvidia(virtual, f"You are {assignment['agent_title']}, a Tarot agent. {assignment['agent_role']}.\n{contextual_prompt}", env)
        if provider == "nous":
            return call_hermes_candidate(virtual, f"You are {assignment['agent_title']}, a Tarot agent. {assignment['agent_role']}.\n{contextual_prompt}")
        raise RuntimeError(f"verified dynamic transport is not implemented for {provider}")

    outcomes: dict[str, tuple[str, str]] = {}
    if assignments:
        workers = min(max(1, max_agents), len(assignments), int(deck.get("agents", {}).get("max_parallel_specialists", 20)))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="tarot-card-agent") as pool:
            futures = {pool.submit(run_assignment, assignment): assignment for assignment in assignments}
            for future in as_completed(futures):
                assignment = futures[future]
                try:
                    outcomes[assignment["agent_card"]] = ("success", future.result())
                except urllib.error.HTTPError as exc:
                    outcomes[assignment["agent_card"]] = ("cooldown", f"HTTP {exc.code}")
                except Exception as exc:
                    outcomes[assignment["agent_card"]] = ("cooldown", type(exc).__name__)
        for assignment in assignments:
            status, detail = outcomes[assignment["agent_card"]]
            if status == "success":
                reports.append({"agent_card": assignment["agent_card"], "agent_title": assignment["agent_title"], "llm_key": assignment["llm_key"], "output": detail})
                log_event(deck, "success", assignment["agent_card"], "dynamic card/key agent report")
            else:
                cooldown_key(deck, assignment["llm_key"], 60 if detail == "HTTP 429" else 30, detail)

    final: dict[str, Any] = {"reports": reports, "partial": True, "dynamic_agent_plan": agent_plan, "rag": {"snippets": len(rag_items), "characters": sum(len(item["excerpt"]) for item in rag_items)}}
    aggregator = agent_plan.get("aggregator")
    if aggregator and aggregator["provider"] == "openai-codex":
        try:
            virtual = {"provider": "openai-codex", "model": aggregator["model"], "profile": "warden"}
            synthesis = f"You are {aggregator['agent_title']}, the final Tarot agent. Synthesize these independently produced reports for the task. Use compact local evidence only when relevant.\n{contextual_prompt}\n\nReports:\n" + json.dumps(reports)
            final["final"] = call_codex(virtual, synthesis)
            final["partial"] = False
            log_event(deck, "success", aggregator["agent_card"], "dynamic final aggregation")
        except Exception as exc:
            log_event(deck, "cooldown", aggregator["agent_card"], type(exc).__name__)
    save_deck(deck_path, deck)
    return final


def print_status(deck: dict[str, Any]) -> None:
    now = time.time()
    print("Tarot Router deck")
    for card in cards(deck):
        ok, reason = eligible(card, now)
        print(f"{card['arcana']:7} {card['title']:22} {card['id']:24} {card['state']:8} {reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tarot Router provider deck")
    parser.add_argument("--deck", type=Path, default=DEFAULT_DECK)
    parser.add_argument("--env", type=Path, help="Optional Hermes .env used only for preflight/live calls")
    parser.add_argument("--rag-db", type=Path, default=DEFAULT_RAG_DB, help="Local SQLite FTS5 retrieval index")
    parser.add_argument("--keys", type=Path, default=DEFAULT_KEYS, help="Solomon's Keys reference manifest (never raw secrets)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("status")
    card_cmd = sub.add_parser("cards")
    card_sub = card_cmd.add_subparsers(dest="cards_command", required=True)
    card_sub.add_parser("list")
    for state in ("ready", "stage", "disable"):
        p = card_sub.add_parser(state)
        p.add_argument("card_id")
    add = card_sub.add_parser("add-staged")
    add.add_argument("--id", required=True); add.add_argument("--provider", required=True); add.add_argument("--model", required=True)
    add.add_argument("--required-env", default="")
    scout_cmd = sub.add_parser("scout")
    rag = sub.add_parser("rag", help="Local retrieval index and bounded query commands")
    rag_sub = rag.add_subparsers(dest="rag_command", required=True)
    rag_index = rag_sub.add_parser("index")
    rag_index.add_argument("paths", nargs="+", type=Path)
    rag_query = rag_sub.add_parser("query")
    rag_query.add_argument("--query", required=True)
    rag_query.add_argument("--limit", type=int, default=5)
    rag_query.add_argument("--budget", type=int, default=3200)
    rag_sub.add_parser("stats")
    moa_cmd = sub.add_parser("moa", help="Context-aware MoA dry-run")
    moa_cmd.add_argument("--prompt", required=True)
    moa_cmd.add_argument("--limit", type=int, default=5)
    moa_cmd.add_argument("--budget", type=int, default=3200)
    keys_cmd = sub.add_parser("keys", help="Solomon's Keys reference status; never prints values")
    keys_cmd.add_argument("action", choices=["status"], nargs="?", default="status")
    agents_cmd = sub.add_parser("agents", help="Tarot multi-agent stage plan")
    agents_cmd.add_argument("--prompt")
    agents_cmd.add_argument("--registry", action="store_true", help="List the one-to-one Tarot-card agent registry")
    agents_cmd.add_argument("--limit", type=int, default=5)
    agents_cmd.add_argument("--budget", type=int, default=3200)
    route = sub.add_parser("route")
    route.add_argument("--prompt", required=True)
    route.add_argument("--execute", action="store_true", help="Make live provider calls; default is dry-run")
    route.add_argument("--max-agents", type=int, default=20, help="Maximum concurrent ready specialists (1-20 by deck policy)")
    route.add_argument("--no-rag", action="store_true", help="Do not retrieve local context for this route")
    cool = sub.add_parser("cooldown")
    cool_sub = cool.add_subparsers(dest="cool_command", required=True)
    cool_sub.add_parser("show")
    clear = cool_sub.add_parser("clear"); clear.add_argument("card_id")
    args = parser.parse_args(argv)
    deck = load_deck(args.deck)
    errors = validate(deck)
    if errors:
        print(json.dumps({"valid": False, "errors": errors}, indent=2)); return 2
    if args.command == "validate":
        print(json.dumps({"valid": True, "cards": len(cards(deck))})); return 0
    if args.command == "status": print_status(deck); return 0
    if args.command == "cards":
        if args.cards_command == "list": print_status(deck); return 0
        if args.cards_command == "add-staged":
            if any(c["id"] == args.id for c in cards(deck)): raise ValueError("card already exists")
            cards(deck).append({"id": args.id, "arcana": "minor", "title": args.id.replace("-", " ").title(), "provider": args.provider, "model": args.model, "role": "candidate", "state": "staged", "transport": "hermes", "required_env": [x for x in args.required_env.split(",") if x], "cooldown_until": 0, "description": "Operator-proposed staged card."})
        else:
            card = card_by_id(deck, args.card_id); card["state"] = {"ready": "ready", "stage": "staged", "disable": "disabled"}[args.cards_command]
            log_event(deck, "state", card["id"], card["state"])
        save_deck(args.deck, deck); print("deck updated"); return 0
    if args.command == "scout":
        result = scout(deck, parse_env(args.env)); print(json.dumps(result, indent=2)); return 0
    if args.command == "rag":
        if args.rag_command == "index":
            print(json.dumps(tarot_rag.index_paths(args.rag_db, args.paths), indent=2)); return 0
        if args.rag_command == "query":
            print(json.dumps(tarot_rag.retrieve(args.rag_db, args.query, args.limit, args.budget), indent=2)); return 0
        print(json.dumps(tarot_rag.stats(args.rag_db), indent=2)); return 0
    if args.command == "moa":
        items = tarot_rag.retrieve(args.rag_db, args.prompt, args.limit, args.budget)
        print(json.dumps(tarot_moa.plan(deck, args.prompt, items), indent=2)); return 0
    if args.command == "keys":
        print(json.dumps({"component": "Solomon's Keys", "handles": solomons_keys.public_status(solomons_keys.load(args.keys), parse_env(args.env))}, indent=2)); return 0
    if args.command == "agents":
        if args.registry:
            print(json.dumps(tarot_agents.registry(deck, solomons_keys.load(args.keys)), indent=2)); return 0
        if not args.prompt:
            raise ValueError("agents requires --prompt or --registry")
        items = tarot_rag.retrieve(args.rag_db, args.prompt, args.limit, args.budget)
        print(json.dumps(tarot_agents.plan(deck, args.prompt, items, solomons_keys.load(args.keys)), indent=2)); return 0
    if args.command == "cooldown":
        if args.cool_command == "show":
            print(json.dumps([{ "card": c["id"], "cooldown_until": c.get("cooldown_until", 0)} for c in cards(deck)], indent=2)); return 0
        card = card_by_id(deck, args.card_id); card["cooldown_until"] = 0; log_event(deck, "cooldown_clear", card["id"], "operator clear"); save_deck(args.deck, deck); print("cooldown cleared"); return 0
    rag_items = [] if args.no_rag else tarot_rag.retrieve(args.rag_db, args.prompt)
    moa = tarot_moa.plan(deck, args.prompt, rag_items)
    agent_plan = tarot_agents.plan(deck, args.prompt, rag_items, solomons_keys.load(args.keys))
    if not args.execute:
        print(json.dumps({"mode": "dry-run", "moa": moa, "agents": agent_plan, "sequential_plan": plan(deck)}, indent=2)); return 0
    print(json.dumps(execute(deck, args.prompt, parse_env(args.env), args.deck, rag_items, max_agents=max(1, args.max_agents), keys_path=args.keys), indent=2)); return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as exc:
        print(f"tarot-router: {exc}", file=sys.stderr)
        raise SystemExit(2)
