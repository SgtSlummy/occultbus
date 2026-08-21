"""Installable OccultBus command-line bootstrapper."""
from __future__ import annotations

import argparse
import os
import shutil
from importlib import resources
from pathlib import Path


def bootstrap(home: Path) -> None:
    source = resources.files("occultbus").joinpath("data")
    for item in source.iterdir():
        destination = home / item.name
        if item.is_dir():
            if not destination.exists():
                shutil.copytree(item, destination)
        elif not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(item.read_bytes())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--home", type=Path)
    parser.add_argument("--help", action="store_true")
    known, remaining = parser.parse_known_args(argv)
    if known.help:
        print("OccultBus: use `occultbus [--home PATH] <Tarot Router command>`. Example: occultbus agents --registry")
        return 0
    if known.home:
        home = known.home
    elif os.environ.get("OCCULTBUS_HOME"):
        home = Path(os.environ["OCCULTBUS_HOME"])
    else:
        cwd = Path.cwd()
        home = cwd if (cwd / "deck.json").exists() else Path.home() / ".occultbus"
    home.mkdir(parents=True, exist_ok=True)
    bootstrap(home)
    os.environ["OCCULTBUS_HOME"] = str(home)
    from tarot_router import main as router_main
    return router_main(remaining)
