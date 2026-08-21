import json
import unittest
from pathlib import Path
from unittest.mock import patch

import solomons_keys
import tarot_agents
import tarot_router as router


class SolomonKeysAndAgentsTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).parent
        self.deck = router.load_deck(root / "deck.json")
        self.keys = solomons_keys.load(root / "solomons_keys.json")

    def test_key_status_never_serializes_secret_value(self):
        secret = "do-not-leak-this-value"
        payload = json.dumps(solomons_keys.public_status(self.keys, {"NVIDIA_API_KEY": secret}))
        self.assertNotIn(secret, payload)

    def test_twenty_cards_and_keys_are_independent(self):
        cards = tarot_agents.load_cards()
        self.assertEqual(20, len(cards))
        self.assertEqual(20, len(self.keys["handles"]))
        self.assertTrue(all("route" in key["llm"] for key in self.keys["handles"]))
        self.assertEqual(20, len({card["id"] for card in cards}))
        self.assertTrue(all("paired_tarot_card" not in key for key in self.keys["handles"]))
        self.assertEqual("dynamic-rag-match", self.deck["agents"]["mode"])

    def test_dynamic_match_uses_verified_keys_without_static_pairing(self):
        verified = {"key-codex-oauth": "verified", "key-nvidia-nim": "verified", "key-nous-oauth": "verified", "key-local-ollama": "verified"}
        with patch.object(tarot_agents, "verification_status", return_value=verified):
            result = tarot_agents.plan(self.deck, "Implement and debug a Python security feature", [], self.keys, max_agents=20)
        self.assertEqual("dynamic-rag-card-key-match", result["mode"])
        self.assertEqual(3, len(result["dynamic_assignments"]))  # Codex is reserved for aggregation.
        self.assertEqual("key-codex-oauth", result["aggregator"]["llm_key"])
        self.assertNotIn(result["aggregator"]["agent_card"], {pair["agent_card"] for pair in result["dynamic_assignments"]})
        self.assertTrue(all(pair["agent_card"].startswith("card-") for pair in result["dynamic_assignments"]))
        self.assertTrue(all(pair["llm_key"].startswith("key-") for pair in result["dynamic_assignments"]))


if __name__ == "__main__":
    unittest.main()
