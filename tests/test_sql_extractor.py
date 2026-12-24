"""Extraction cases for scripts/sql_extractor.py. Run from the repo root: python -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from sql_extractor import clean_sql  # noqa: E402

F = "```"
CASES = {
    "sql fence": (f"{F}sql\nSELECT 1\n{F}", "SELECT 1"),
    "sqlite fence": (f"{F}sqlite\nSELECT 1\n{F}", "SELECT 1"),
    "bare fence": (f"{F}\nSELECT 1\n{F}", "SELECT 1"),
    "label on the query's line": (f"{F}sql SELECT 1{F}", "SELECT 1"),
    "unclosed fence": (f"Here it is:\n{F}sql\nSELECT 1", "SELECT 1"),
    "first of two blocks": (f"{F}sql\nSELECT 1\n{F}\n{F}sql\nSELECT 2\n{F}", "SELECT 1"),
    "SELECT on the fence line": (f"{F}SELECT\n1\n{F}", "SELECT\n1"),
    "VALUES on the fence line": (f"{F}VALUES\n(1), (2)\n{F}", "VALUES\n(1), (2)"),
    "raw SQL": ("SELECT 1", "SELECT 1"),
    "raw SELECT, stray closing fence": (f"SELECT 1;\n{F}", "SELECT 1;"),
    "raw WITH, stray closing fence, then prose": (
        f"WITH a AS (SELECT 1) SELECT * FROM a;\n{F}\nThis returns one row.",
        "WITH a AS (SELECT 1) SELECT * FROM a;",
    ),
    "prose starting with Select, fenced query": (
        f"Select rows from Matches:\n{F}sql\nSELECT 1\n{F}",
        "SELECT 1",
    ),
    "prose starting with With, fenced query": (f"With this query:\n{F}sql\nSELECT 1\n{F}", "SELECT 1"),
    "empty reply": ("", ""),
}


class CleanSqlTest(unittest.TestCase):
    def test_cases(self):
        for name, (reply, expected) in CASES.items():
            with self.subTest(name):
                self.assertEqual(clean_sql(reply), expected)


if __name__ == "__main__":
    unittest.main()
