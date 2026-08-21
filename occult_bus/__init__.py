"""OccultBus: Full-stack local service for dynamic Card/Key/RAG/Memory routing."""

from pathlib import Path
import os
import sys

__version__ = "1.0.0"

# Ensure the project root is in path for imports
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# Import core modules
from . import service, core, memory, optimization, providers, integrations

__all__ = ["__version__", "service", "core", "memory", "optimization", "providers", "integrations"]