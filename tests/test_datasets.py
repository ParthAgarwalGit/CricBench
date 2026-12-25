"""Each gold file has the documented number of questions and instances, with unique ids."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from cric_loader import load_cricbench  # noqa: E402

COUNTS = {"test": (132, 528), "odi": (99, 396), "t20i": (104, 416), "ipl": (200, 922)}


class Datasets(unittest.TestCase):
    def test_counts_and_ids(self):
        for fmt, (questions, count) in COUNTS.items():
            with self.subTest(format=fmt):
                rows = load_cricbench(str(ROOT / "data" / "full_datasets" / f"{fmt}.json"), "")
                self.assertEqual(len(rows), count)
                self.assertEqual(len({r["base_question_id"] for r in rows}), questions)
                keys = {(r["base_question_id"], r["language"], r["variant_num"]) for r in rows}
                self.assertEqual(len(keys), count)


if __name__ == "__main__":
    unittest.main()
