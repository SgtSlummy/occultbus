import tempfile
import unittest
from pathlib import Path

from unittest.mock import patch

from occultbus_api import ensure_api_key, is_authorized, validate_host, serve


class OccultBusApiTests(unittest.TestCase):
    def test_generated_api_key_is_stable_and_not_part_of_provider_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            first = ensure_api_key(home)
            second = ensure_api_key(home)
            self.assertEqual(first, second)
            self.assertGreaterEqual(len(first), 32)
            self.assertTrue((home / "occultbus_api_key.txt").is_file())

    def test_bearer_auth_requires_exact_generated_key(self):
        key = "local-test-key"
        self.assertTrue(is_authorized("Bearer local-test-key", key))
        self.assertFalse(is_authorized("Bearer wrong", key))
        self.assertFalse(is_authorized(None, key))
    def test_api_rejects_non_loopback_host(self):
        self.assertEqual("127.0.0.1", validate_host("127.0.0.1"))
        with self.assertRaises(ValueError):
            validate_host("0.0.0.0")
    def test_empty_existing_api_key_file_is_regenerated(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            home.mkdir(exist_ok=True)
            (home / "occultbus_api_key.txt").write_text("\n", encoding="utf-8")
            key = ensure_api_key(home)
            self.assertGreaterEqual(len(key), 32)
    def test_serve_rejects_non_loopback_host_before_server_creation(self):
        with tempfile.TemporaryDirectory() as tmp, patch("occultbus_api.ThreadingHTTPServer") as server:
            with self.assertRaises(ValueError):
                serve(Path(tmp), "0.0.0.0", 8787, None)
            server.assert_not_called()
    def test_serve_bootstraps_fresh_home_before_server_creation(self):
        with tempfile.TemporaryDirectory() as tmp, patch("occultbus_api.ThreadingHTTPServer") as server:
            serve(Path(tmp), "127.0.0.1", 8787, None)
            self.assertTrue((Path(tmp) / "deck.json").is_file())
            server.assert_called_once()


if __name__ == "__main__":
    unittest.main()
