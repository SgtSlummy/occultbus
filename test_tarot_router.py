import copy
import json
import tempfile
import unittest
from pathlib import Path

import tarot_router as tr


class TarotRouterTests(unittest.TestCase):
    def setUp(self):
        self.deck = tr.load_deck(Path(__file__).with_name("deck.json"))

    def test_deck_is_valid(self):
        self.assertEqual([], tr.validate(self.deck))

    def test_plan_is_sequential_and_excludes_staged_cards(self):
        steps = tr.plan(self.deck, now=1)
        self.assertEqual("seeker-ollama", steps[0]["card"])
        self.assertEqual("star-nvidia-nim", steps[1]["card"])
        self.assertEqual("staged", steps[2]["skip"])
        self.assertEqual("high-priestess-codex", steps[-1]["card"])
        self.assertEqual("aggregate", steps[-1]["phase"])

    def test_cooldown_skips_only_the_affected_card(self):
        deck = copy.deepcopy(self.deck)
        tr.card_by_id(deck, "star-nvidia-nim")["cooldown_until"] = 200
        planned = {entry["card"]: entry for entry in tr.plan(deck, now=100)}
        self.assertEqual("cooling", planned["star-nvidia-nim"]["skip"])
        self.assertEqual("final synthesis after sequential candidates", planned["high-priestess-codex"]["reason"])

    def test_state_change_persists(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "deck.json"
            path.write_text(json.dumps(self.deck), encoding="utf-8")
            deck = tr.load_deck(path)
            tr.card_by_id(deck, "sun-nous-free")["state"] = "ready"
            tr.save_deck(path, deck)
            self.assertEqual("ready", tr.card_by_id(tr.load_deck(path), "sun-nous-free")["state"])

    def test_disabled_card_is_not_eligible(self):
        card = tr.card_by_id(self.deck, "moon-gemini")
        card["state"] = "disabled"
        self.assertEqual((False, "disabled"), tr.eligible(card, now=1))


if __name__ == "__main__":
    unittest.main()
