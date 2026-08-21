"""OccultBus desktop UI: provider setup without LLM or credential entry."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

import tkinter as tk
from tkinter import messagebox, ttk

import solomons_keys
import tarot_agents
import tarot_rag
import tarot_router

DEFAULT_HOME = Path(os.environ.get("OCCULTBUS_HOME", str(Path(__file__).resolve().parent)))
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
ENV_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


class ProviderRegistry:
    """Mutates reference-only Solomon key records; it never accepts an API value."""

    def __init__(self, home: Path):
        self.home = Path(home)
        self.keys_path = self.home / "solomons_keys.json"

    def _load(self) -> dict[str, Any]:
        return json.loads(self.keys_path.read_text(encoding="utf-8"))

    def _save(self, data: dict[str, Any]) -> None:
        fd, name = tempfile.mkstemp(dir=self.home, prefix=".keys-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, sort_keys=True)
                handle.write("\n")
            os.replace(name, self.keys_path)
        except Exception:
            Path(name).unlink(missing_ok=True)
            raise

    def add_provider(self, provider: str, model: str, adapter: str, env_reference: str = "") -> dict[str, Any]:
        provider, model, adapter, env_reference = provider.strip().lower(), model.strip(), adapter.strip().lower(), env_reference.strip()
        if not ID_RE.fullmatch(provider):
            raise ValueError("Provider ID must use lowercase letters, numbers, dashes, or underscores.")
        if not model:
            raise ValueError("Model is required.")
        if not ID_RE.fullmatch(adapter):
            raise ValueError("Adapter ID must use lowercase letters, numbers, dashes, or underscores.")
        if any(tarot_rag.SECRET_VALUE_RE.search(value) or tarot_rag.HIGH_ENTROPY_ASSIGNMENT_RE.search(value) for value in (provider, model, adapter, env_reference)):
            raise ValueError("Secret-like values are not accepted. Enter only a provider route and environment-variable reference.")
        if env_reference and not ENV_RE.fullmatch(env_reference):
            raise ValueError("Environment reference must be uppercase letters, numbers, and underscores only.")
        data = self._load()
        base = "key-" + provider
        existing = {item["id"] for item in data["handles"]}
        handle_id, suffix = base, 2
        while handle_id in existing:
            handle_id = f"{base}-{suffix}"; suffix += 1
        record = {
            "id": handle_id,
            "provider": provider,
            "authorization": "environment reference" if env_reference else "operator-managed reference",
            "env_reference": env_reference or None,
            "state": "staged",
            "scope": [],
            "llm": {
                "provider": provider,
                "model": model,
                "tarot_llm_card": None,
                "route": {"adapter": adapter, "provider": provider, "model": model, "credential_reference": env_reference or None, "status": "candidate-unverified"},
            },
            "notes": "Added through OccultBus UI. No credential value stored; verify route before activation.",
        }
        data["handles"].append(record)
        self._save(data)
        return record


class OccultBusApp(tk.Tk):
    def __init__(self, home: Path = DEFAULT_HOME):
        super().__init__()
        self.home = Path(home)
        self.title("OccultBus")
        self.geometry("980x680")
        self.minsize(820, 560)
        self.registry = ProviderRegistry(self.home)
        self._build()
        self.refresh()

    def _build(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self.dashboard = ttk.Frame(notebook); notebook.add(self.dashboard, text="Dashboard")
        self.providers = ttk.Frame(notebook); notebook.add(self.providers, text="Providers")
        self.cards = ttk.Frame(notebook); notebook.add(self.cards, text="Tarot Agents")
        self.planner = ttk.Frame(notebook); notebook.add(self.planner, text="Route Planner")
        self._build_dashboard(); self._build_providers(); self._build_cards(); self._build_planner()

    def _build_dashboard(self) -> None:
        self.dashboard_text = tk.Text(self.dashboard, height=20, wrap="word", state="disabled")
        self.dashboard_text.pack(fill="both", expand=True, padx=12, pady=12)

    def _build_providers(self) -> None:
        left, right = ttk.Frame(self.providers), ttk.LabelFrame(self.providers, text="Add provider reference (no API key field)")
        left.pack(side="left", fill="both", expand=True, padx=(12, 6), pady=12); right.pack(side="right", fill="y", padx=(6, 12), pady=12)
        self.provider_tree = ttk.Treeview(left, columns=("provider", "model", "state", "env"), show="headings")
        for name, width in [("provider", 130), ("model", 200), ("state", 110), ("env", 170)]: self.provider_tree.heading(name, text=name.title()); self.provider_tree.column(name, width=width)
        self.provider_tree.pack(fill="both", expand=True)
        self.provider_vars = {name: tk.StringVar() for name in ("provider", "model", "adapter", "env")}
        for label, name in [("Provider ID", "provider"), ("Model", "model"), ("Adapter", "adapter"), ("Environment reference", "env")]:
            ttk.Label(right, text=label).pack(anchor="w", padx=8, pady=(8, 0)); ttk.Entry(right, textvariable=self.provider_vars[name], width=34).pack(padx=8, pady=(0, 4))
        ttk.Button(right, text="Add staged provider", command=self.add_provider).pack(fill="x", padx=8, pady=12)
        ttk.Label(right, text="Credentials stay outside this UI.\nSet only the variable reference, then verify.", wraplength=230).pack(padx=8, pady=(0, 8))

    def _build_cards(self) -> None:
        self.card_tree = ttk.Treeview(self.cards, columns=("role", "capabilities"), show="headings")
        self.card_tree.heading("role", text="Agent role"); self.card_tree.heading("capabilities", text="Capabilities")
        self.card_tree.column("role", width=280); self.card_tree.column("capabilities", width=520)
        self.card_tree.pack(fill="both", expand=True, padx=12, pady=12)

    def _build_planner(self) -> None:
        ttk.Label(self.planner, text="Describe the task. OccultBus returns a local RAG/card-key plan without dispatching models.").pack(anchor="w", padx=12, pady=(12, 4))
        self.prompt_box = tk.Text(self.planner, height=7, wrap="word"); self.prompt_box.pack(fill="x", padx=12)
        ttk.Button(self.planner, text="Plan route", command=self.plan_route).pack(anchor="w", padx=12, pady=8)
        self.plan_output = tk.Text(self.planner, wrap="word", state="disabled"); self.plan_output.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _set_text(self, widget: tk.Text, text: str) -> None:
        widget.configure(state="normal"); widget.delete("1.0", "end"); widget.insert("1.0", text); widget.configure(state="disabled")

    def refresh(self) -> None:
        keys = self.registry._load()["handles"]
        cards = tarot_agents.load_cards()
        verified = tarot_agents.verification_status()
        self._set_text(self.dashboard_text, "OccultBus\n\n" + f"State directory: {self.home}\nTarot agent cards: {len(cards)}\nSolomon LLM handles: {len(keys)}\nVerified LLM handles: {sum(verified.get(k['id']) == 'verified' for k in keys)}\n\nTarot cards are agent personas. Solomon's Keys are LLM/provider handles. Matching is dynamic per task.")
        for tree in (self.provider_tree, self.card_tree):
            tree.delete(*tree.get_children())
        for key in keys:
            self.provider_tree.insert("", "end", values=(key["provider"], key["llm"]["model"], verified.get(key["id"], key["state"]), key.get("env_reference") or ""))
        for card in cards:
            self.card_tree.insert("", "end", text=card["title"], values=(card["role"], ", ".join(card["capabilities"])))

    def add_provider(self) -> None:
        try:
            record = self.registry.add_provider(self.provider_vars["provider"].get(), self.provider_vars["model"].get(), self.provider_vars["adapter"].get(), self.provider_vars["env"].get())
            messagebox.showinfo("Provider staged", f"Added {record['id']} as a staged provider reference.")
            for value in self.provider_vars.values(): value.set("")
            self.refresh()
        except ValueError as exc:
            messagebox.showerror("Provider not added", str(exc))

    def plan_route(self) -> None:
        prompt = self.prompt_box.get("1.0", "end").strip()
        if not prompt:
            messagebox.showerror("Task required", "Enter a task before planning."); return
        old = os.environ.get("OCCULTBUS_HOME")
        os.environ["OCCULTBUS_HOME"] = str(self.home)
        try:
            deck = tarot_router.load_deck(self.home / "deck.json")
            keys = solomons_keys.load(self.home / "solomons_keys.json")
            items = tarot_rag.retrieve(self.home / "rag.sqlite3", prompt)
            plan = tarot_agents.plan(deck, prompt, items, keys)
            self._set_text(self.plan_output, json.dumps(plan, indent=2))
        finally:
            if old is None: os.environ.pop("OCCULTBUS_HOME", None)
            else: os.environ["OCCULTBUS_HOME"] = old


def main() -> int:
    from occultbus.cli import bootstrap
    if os.environ.get("OCCULTBUS_HOME"):
        home = Path(os.environ["OCCULTBUS_HOME"])
    else:
        cwd = Path.cwd()
        home = cwd if (cwd / "deck.json").exists() else Path.home() / ".occultbus"
    home.mkdir(parents=True, exist_ok=True)
    bootstrap(home)
    os.environ["OCCULTBUS_HOME"] = str(home)
    app = OccultBusApp(home)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
