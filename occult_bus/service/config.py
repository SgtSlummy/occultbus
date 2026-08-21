"""OccultBus configuration and defaults."""

import os
from pathlib import Path

# Home directory for OccultBus data
OCCULTBUS_HOME = Path(os.environ.get("OCCULTBUS_HOME", Path.cwd()))

# Default paths
DEFAULT_DECK = OCCULTBUS_HOME / "deck.json"
DEFAULT_KEYS = OCCULTBUS_HOME / "solomons_keys.json"
DEFAULT_RAG_DB = OCCULTBUS_HOME / "rag.sqlite3"

# Service configuration
DEFAULT_HOST = os.environ.get("OCCULTBUS_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("OCCULTBUS_PORT", "8787"))

# Memory and cache paths
MEMORY_DB = OCCULTBUS_HOME / ".occultbus" / "memory.sqlite3"
CACHE_DB = OCCULTBUS_HOME / ".occultbus" / "cache.sqlite3"
CACHE_HITS_FILE = OCCULTBUS_HOME / ".occultbus" / "cache_hits.txt"

# Token budget defaults
DEFAULT_MAX_TOKENS = 4000
DEFAULT_RAG_BUDGET = 800  # characters

# API key (optional, for protected access)
API_KEY = os.environ.get("OCCULTBUS_API_KEY")

# Ensure directories exist
MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)