"""
Data Match Accuracy (DMA): does a predicted query return the gold query's data?

The gold rows and the predicted rows are compared as values, not as SQL text:

- Rows are compared as a multiset: row order does not matter, duplicate rows do.
- Floats are rounded to 2 decimals, with ties away from zero as in SQLite's ROUND.
  5 and 5.0 are equal, and NULL equals only NULL.
- Every gold column must be in the prediction, but extra predicted columns and a
  different column order are accepted. Column names are not compared.

The columns must match as whole rows: one assignment of gold columns to predicted
columns has to reproduce all gold rows, with as many predicted rows as gold rows.
"""

import math
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional


def _round2(v: float) -> float:
    """Round like SQLite's ROUND(v, 2). Python's round() takes 10.125 to 10.12, which
    would reject a prediction that rounds the same value in SQL and gets 10.13."""
    if math.isfinite(v) and (v * 8).is_integer():  # only eighths can be exact ties
        return float(Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return round(v, 2)


def _normalize(rows) -> List[tuple]:
    return [
        tuple(_round2(v) if isinstance(v, float) else v
              for v in (r if isinstance(r, (list, tuple)) else (r,)))
        for r in rows
    ]


def dma_match(gold_rows, pred_rows: Optional[list]) -> bool:
    """True if the prediction contains the gold result. pred_rows is None when the
    predicted SQL failed or timed out."""
    if pred_rows is None:
        return False
    gold, pred = _normalize(gold_rows), _normalize(pred_rows)
    if len(gold) != len(pred):
        return False
    if not gold:
        return True
    if len(pred[0]) < len(gold[0]):
        return False
    if Counter(gold) == Counter(pred):
        return True

    gold_cols, pred_cols = list(zip(*gold)), list(zip(*pred))
    pred_counts = [Counter(c) for c in pred_cols]
    candidates = [[i for i, c in enumerate(pred_counts) if c == Counter(g)] for g in gold_cols]
    if not all(candidates):
        return False

    # Assign gold columns one at a time and drop an assignment as soon as the columns
    # chosen so far do not reproduce the same gold columns row by row.
    def assign(chosen: List[int]) -> bool:
        k = len(chosen)
        if k and Counter(zip(*(pred_cols[i] for i in chosen))) != Counter(zip(*gold_cols[:k])):
            return False
        if k == len(gold_cols):
            return True
        return any(assign(chosen + [i]) for i in candidates[k] if i not in chosen)

    return assign([])
