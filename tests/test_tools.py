"""The audit tools: time limits, verdict correction, and tables that match the result files."""

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import rescore_results  # noqa: E402
import update_tables  # noqa: E402

GOLD = "SELECT a FROM t"


class RescoreResults(unittest.TestCase):
    def test_limits(self):
        self.assertEqual(rescore_results.limits("test", "gpt-6-luna"), (60, 300))
        self.assertEqual(rescore_results.limits("test", "gemma-2-9b-it"), (20,))
        self.assertEqual(rescore_results.limits("odi", "gpt-6-luna"), (20,))

    def rescore(self, folder, *options):
        argv = ["rescore_results.py", "--files", str(folder / "final_*.json"), "--config", str(folder / "config.yaml"),
                "--cache", str(folder / "cache.jsonl"), "--workers", "1", *options]
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.object(rescore_results, "require_sqlite"):
            rescore_results.main()
        return out.getvalue()

    def test_wrong_verdicts_are_reported_and_corrected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            con = sqlite3.connect(folder / "odi.db")
            con.executescript("CREATE TABLE t (a); INSERT INTO t VALUES (1), (2);")
            con.close()
            (folder / "gold.json").write_text(json.dumps([{"base_question_id": 0, "query": GOLD}]))
            (folder / "config.yaml").write_text(yaml.safe_dump(
                {"paths": {"odi_db": str(folder / "odi.db"), "odi_gold": str(folder / "gold.json")}}))
            # correct answer saved as failed, wrong answer saved as correct, failing SQL, correct verdict
            answers = [("english", "SELECT a, 1 FROM t", 0, 0), ("hindi", "SELECT 3", 1, 1),
                       ("punjabi", "SELECT", 1, 0), ("telugu", GOLD, 1, 1)]
            records = [{"base_question_id": 0, "language": lang, "gold_sql": GOLD, "generated_sql": sql,
                        "ex_correct": ex, "dma": dma} for lang, sql, ex, dma in answers]
            scores = rescore_results.summary_scores(records)
            data = {"model": "m", "summary": {"n": 4, **scores.pop(None), "by_language": scores}, "records": records}
            path = folder / "final_odi_m.json"
            path.write_text(json.dumps(data, indent=1))
            before = path.read_bytes()

            self.assertIn("3 verdicts differ", self.rescore(folder))
            self.assertEqual(path.read_bytes(), before)  # report only

            self.rescore(folder, "--write")
            fixed = json.loads(path.read_text())
            self.assertEqual([(r["ex_correct"], r["dma"]) for r in fixed["records"]],
                             [(1, 1), (1, 0), (0, 0), (1, 1)])
            self.assertEqual((fixed["summary"]["EX"], fixed["summary"]["DMA"]), (75.0, 50.0))
            self.assertIn("0 verdicts differ", self.rescore(folder))


class UpdateTables(unittest.TestCase):
    def test_published_tables_match_the_result_files(self):
        for path, make_row in update_tables.TABLES:
            with self.subTest(path=path.name):
                self.assertEqual(update_tables.updated(path, make_row)[1], [])


if __name__ == "__main__":
    unittest.main()
