"""The DMA rule in scripts/dma_eval.py."""

import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dma_eval import dma_match  # noqa: E402


class DmaMatch(unittest.TestCase):
    def test_rounding_in_sql_is_accepted(self):
        con = sqlite3.connect(":memory:")
        for value in (10.125, -10.125, 0.375, 2.675, 10.12, 1 / 3):
            rounded = con.execute("SELECT ROUND(?, 2)", (value,)).fetchone()
            with self.subTest(value=value):
                self.assertTrue(dma_match([(value,)], [rounded]))

    def test_different_values_are_rejected(self):
        self.assertFalse(dma_match([(10.125,)], [(10.12,)]))
        self.assertFalse(dma_match([(9.6246,)], [(9.6281,)]))

    def test_row_and_column_order_and_extra_columns(self):
        gold = [("a", 1), ("b", 2)]
        self.assertTrue(dma_match(gold, [(2, "x", "b"), (1, "x", "a")]))
        self.assertFalse(dma_match(gold, [(1, "b"), (2, "a")]))
        self.assertFalse(dma_match(gold, gold + [("b", 2)]))
        self.assertFalse(dma_match(gold, None))


if __name__ == "__main__":
    unittest.main()
