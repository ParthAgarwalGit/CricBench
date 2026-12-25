"""Tests for the prompt parts agentic_eval.py removes, and for count_genuine.
Run: python -m unittest discover tests"""

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from count_genuine import count_genuine  # noqa: E402
from prompt_builder import RAW_SQL_DK, RAW_SQL_USER, build_prompts, drop_raw_sql_rule  # noqa: E402


class AgentPrompts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.db = str(self.tmp / "t.db")
        conn = sqlite3.connect(self.db)
        conn.execute("CREATE TABLE Matches (match_id INTEGER)")
        conn.close()

    def test_no_raw_sql_rule_left_for_the_agent(self):
        prompts = sorted((ROOT / "evaluation_prompts").glob("dk_prompt_*.sql"))
        self.assertEqual(len(prompts), 4)
        for path in prompts:
            with self.subTest(path.name):
                system, user = build_prompts("Who won?", self.db, dk_prompt_path=str(path))
                for text in (drop_raw_sql_rule(system, RAW_SQL_DK), drop_raw_sql_rule(user, RAW_SQL_USER)):
                    self.assertNotIn("raw sql", text.lower())
                    self.assertNotIn("markdown", text.lower())

    def test_reworded_rule_is_an_error(self):
        with self.assertRaises(ValueError):
            drop_raw_sql_rule("Question: x\nReturn only raw SQL.", RAW_SQL_USER)

    def test_response_cut_off_before_any_text_counts_as_answered(self):
        rows = [{"raw_response": "SELECT 1", "truncated": False}, {"raw_response": "", "truncated": True},
                {"raw_response": "", "truncated": False}]
        path = self.tmp / "c.jsonl"
        path.write_text("".join(json.dumps({"base_question_id": i, "language": "english", **r}) + "\n"
                                for i, r in enumerate(rows)))
        self.assertEqual(count_genuine(str(path), "ipl"), 2)


if __name__ == "__main__":
    unittest.main()
