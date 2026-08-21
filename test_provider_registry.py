import json
import shutil
import tempfile
import unittest
from pathlib import Path

from occultbus_ui import ProviderRegistry


class ProviderRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        root = Path(__file__).parent
        for name in ["solomons_keys.json", "deck.json", "tarot_agent_cards.json"]:
            shutil.copy2(root / name, self.home / name)
        self.registry = ProviderRegistry(self.home)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_provider_creates_candidate_reference_without_secret_value(self):
        handle = self.registry.add_provider(
            provider="demo-provider",
            model="demo-model-v1",
            adapter="custom-openai-compatible",
            env_reference="DEMO_PROVIDER_API_KEY",
        )
        saved = json.loads((self.home / "solomons_keys.json").read_text(encoding="utf-8"))
        record = next(item for item in saved["handles"] if item["id"] == handle["id"])
        self.assertEqual("candidate-unverified", record["llm"]["route"]["status"])
        self.assertEqual("DEMO_PROVIDER_API_KEY", record["env_reference"])
        self.assertNotIn("api_value", record)
        self.assertNotIn("secret", json.dumps(record).lower())

    def test_add_provider_rejects_invalid_identifier_and_environment_name(self):
        with self.assertRaises(ValueError):
            self.registry.add_provider("bad provider", "model", "custom", "DEMO_API_KEY")
        with self.assertRaises(ValueError):
            self.registry.add_provider("valid-provider", "model", "custom", "not a valid env")
    def test_add_provider_rejects_secret_like_model_value(self):
        with self.assertRaises(ValueError):
            self.registry.add_provider("valid-provider", "sk-abc1234567890123456789", "custom", "DEMO_API_KEY")
    def test_common_provider_key_shapes_are_rejected(self):
        for value in ["AIzaSyA12345678901234567890", "AKIA1234567890ABCDEF", "A" * 40]:
            with self.assertRaises(ValueError):
                self.registry.add_provider("valid-provider", value, "custom", "DEMO_API_KEY")
    def test_shorter_opaque_token_is_rejected(self):
        with self.assertRaises(ValueError):
            self.registry.add_provider("valid-provider", "Q7vN2kLm9RxT4aBcDeF6gHiJ8oP1sU3w", "custom", "DEMO_API_KEY")


if __name__ == "__main__":
    unittest.main()
