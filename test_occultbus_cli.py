import tempfile
import unittest
from pathlib import Path

from occultbus import cli


class OccultBusCliTests(unittest.TestCase):
    def test_bootstrap_copies_safe_application_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "state"
            cli.bootstrap(home)
            self.assertTrue((home / "deck.json").is_file())
            self.assertTrue((home / "solomons_keys.json").is_file())
            self.assertTrue((home / "tarot_agent_cards.json").is_file())
            self.assertTrue((home / "knowledge" / "ROUTER_CONTEXT.md").is_file())


if __name__ == "__main__":
    unittest.main()
