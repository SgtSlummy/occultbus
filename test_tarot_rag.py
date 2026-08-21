import tempfile
import unittest
from pathlib import Path

import tarot_moa
import tarot_rag
import tarot_router as router


class TarotRagMoATests(unittest.TestCase):
    def test_local_fts_retrieval_respects_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "knowledge.md"
            source.write_text("Tarot Router uses local RAG retrieval to reduce repeated prompt context. " * 30, encoding="utf-8")
            db = root / "rag.sqlite3"
            result = tarot_rag.index_paths(db, [source])
            self.assertEqual(1, result["added"])
            snippets = tarot_rag.retrieve(db, "Tarot Router prompt context", limit=5, char_budget=180)
            self.assertTrue(snippets)
            self.assertLessEqual(sum(len(item["excerpt"]) for item in snippets), 180)
            self.assertEqual("knowledge.md", snippets[0]["source"])

    def test_sensitive_filename_is_never_indexed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "oauth_credentials.json"
            secret.write_text('{"client_secret":"not-for-indexing"}', encoding="utf-8")
            db = root / "rag.sqlite3"
            result = tarot_rag.index_paths(db, [secret])
            self.assertEqual(0, result["added"])
            self.assertEqual([], tarot_rag.retrieve(db, "client secret", limit=5, char_budget=500))

    def test_sensitive_content_is_never_indexed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            secret = root / "notes.json"
            secret.write_text('{"client_secret":"not-for-indexing"}', encoding="utf-8")
            db = root / "rag.sqlite3"
            result = tarot_rag.index_paths(db, [secret])
            self.assertEqual(0, result["added"])
            self.assertEqual([], tarot_rag.retrieve(db, "client secret", limit=5, char_budget=500))

    def test_context_moa_selects_ready_specialist_only(self):
        deck = router.load_deck(Path(__file__).with_name("deck.json"))
        outcome = tarot_moa.plan(deck, "Implement and test Python code", [])
        self.assertEqual("context-aware-moa", outcome["mode"])
        self.assertEqual(["star-nvidia-nim"], outcome["specialists"])
        self.assertEqual("high-priestess-codex", outcome["aggregator"])
        self.assertEqual("parallel-ready-specialists", outcome["dispatch"])

    def test_contextual_prompt_keeps_only_retrieved_excerpt(self):
        items = [{"source": "a.md", "path": "a.md", "chunk": "0", "excerpt": "compact evidence", "score": "0"}]
        prompt = router.build_contextual_prompt("Analyze router", items)
        self.assertIn("compact evidence", prompt)
        self.assertIn("Analyze router", prompt)


if __name__ == "__main__":
    unittest.main()
