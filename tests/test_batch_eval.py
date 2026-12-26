"""Tests for batch_eval.py: the batch body it sends and how it scores the results."""

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import batch_eval  # noqa: E402


class BatchEval(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = str(Path(tmp.name) / "t.db")
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE t (a INTEGER)")
        con.executemany("INSERT INTO t VALUES (?)", [(1,), (2,)])
        con.commit()
        con.close()
        self.instances = [
            {"base_question_id": 4, "language": "english", "variant_num": None,
             "question": "How many rows?", "gold_sql": "SELECT COUNT(*) FROM t", "db_path": self.db},
            {"base_question_id": 4, "language": "hindi", "variant_num": 2,
             "question": "Kitni rows?", "gold_sql": "SELECT COUNT(*) FROM t", "db_path": self.db},
        ]

    def test_batch_body(self):
        body = batch_eval.build_batch(self.instances, "t20i", "openai/gpt-5.4-mini",
                                      {"max_output_tokens": 64000, "reasoning_effort": "high"}, None)
        self.assertEqual(list(body), ["endpoint", "model", "requests"])
        self.assertEqual(body["endpoint"], "/v1/responses")
        self.assertEqual([r["custom_id"] for r in body["requests"]], ["4|english|0", "4|hindi|2"])
        req = body["requests"][0]["body"]
        self.assertEqual(req["max_output_tokens"], 64000)
        self.assertEqual(req["reasoning"], {"effort": "high"})
        self.assertIn("CREATE TABLE t", req["instructions"])
        self.assertIn("How many rows?", req["input"])
        self.assertNotIn("temperature", req)

    def test_scoring(self):
        def answer(text, status="completed"):
            return {"response": {"status_code": 200, "body": {
                "id": "gen-1", "status": status,
                "incomplete_details": {"reason": "max_output_tokens"} if status == "incomplete" else None,
                "usage": {"input_tokens": 10, "output_tokens": 5,
                          "output_tokens_details": {"reasoning_tokens": 3}},
                "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}]}},
                "error": None}
        batch = {"status": "completed", "results": [
            {"custom_id": "4|hindi|2", **answer("SELECT COUNT(*) FROM t", "incomplete")},
            {"custom_id": "4|english|0", **answer("```sql\nSELECT COUNT(*) FROM t\n```")},
        ]}
        records, failed = batch_eval.score_results(batch, self.instances, 20)
        self.assertEqual(failed, [])
        self.assertEqual([(r["language"], r["dma_correct"], r["truncated"]) for r in records],
                         [("english", 1, False), ("hindi", 1, True)])
        self.assertEqual(records[0]["reasoning_tokens"], 3)

    def test_errors_are_listed_for_resending(self):
        batch = {"status": "completed", "results": [
            {"custom_id": "4|english|0", "response": None, "error": {"message": "x"}}]}
        records, failed = batch_eval.score_results(batch, self.instances, 20)
        self.assertEqual(records, [])
        self.assertEqual(failed, ["4:english", "4:hindi:2"])


if __name__ == "__main__":
    unittest.main()
