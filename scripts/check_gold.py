#!/usr/bin/env python3
"""
Run every gold query of the CricBench formats and report the ones that fail, are slow,
or whose result does not match the record's "answer" field. Questions marked "excluded"
are skipped, as the harness skips them.

The harness scores with a time limit (config.yaml timeouts.sql_execution_sec, 20 s).
A gold query that runs longer than that on a machine is skipped by run_eval.py there,
so a question can be scored on one computer and skipped on another. This script runs
each query with a much longer limit and prints its time, so slow queries can be found
and rewritten.

"answer" match uses the DMA rule (dma_eval.dma_match) in both directions, so neither side
may have an extra column: the answer strings are parsed as Python tuples and compared with
the gold rows. It needs every row of the
answer to be written out; questions whose answer is not parsable are listed as such.

Usage (from scripts/):
    python check_gold.py                        # full datasets, all four formats
    python check_gold.py --benchmark ipl --only 176
    python check_gold.py --stratified
"""

import argparse
import ast
import json
import logging
import time
from pathlib import Path

from db_exec import execute_sql
from dma_eval import dma_match
from run_eval import BENCHMARK_ALIASES, CRIC_FORMATS, load_config, resolve_db_path


def parse_answer(answer):
    try:
        return [tuple(r) if isinstance(r, (tuple, list)) else (r,)
                for r in (ast.literal_eval(a) if isinstance(a, str) else a for a in answer)]
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", choices=[*CRIC_FORMATS, *BENCHMARK_ALIASES], help="default: all four")
    ap.add_argument("--stratified", action="store_true", help="check the stratified files instead")
    ap.add_argument("--only", type=int, nargs="*", help="positions to check (default: all)")
    ap.add_argument("--max-seconds", type=float, default=300, help="per-query limit for this check")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

    cfg = load_config(args.config)
    limit = cfg["timeouts"]["sql_execution_sec"]
    formats = [BENCHMARK_ALIASES.get(args.benchmark, args.benchmark)] if args.benchmark else list(CRIC_FORMATS)
    problems = 0
    for fmt in formats:
        keys = CRIC_FORMATS[fmt]
        gold_path = cfg["paths"][keys["stratified_gold_key" if args.stratified else "gold_key"]]
        db = resolve_db_path(cfg["paths"][keys["db_key"]])
        records = json.loads(Path(gold_path).read_text(encoding="utf-8"))
        excluded = sum(1 for r in records if r.get("excluded"))
        print(f"\n== {fmt}: {gold_path} ({len(records) - excluded} questions"
              + (f", {excluded} excluded and not checked" if excluded else "") + f"), harness limit {limit:g}s")
        for i, r in enumerate(records):
            if args.only and i not in args.only:
                continue
            if r.get("excluded"):  # not scored by the harness (cric_loader skips it)
                continue
            start = time.monotonic()
            rows = execute_sql(db, r["query"], timeout_sec=args.max_seconds)
            secs = time.monotonic() - start
            answer = parse_answer(r.get("answer") or [])
            issues = []
            if rows is None:
                issues.append(f"FAILS (error, or over {args.max_seconds:g}s)")
            elif secs > limit:
                issues.append(f"SLOW: over the {limit:g}s harness limit, skipped by run_eval")
            if rows is not None:
                if answer is None:
                    issues.append("answer not parsable")
                elif not (dma_match(rows, answer) and dma_match(answer, rows)):
                    issues.append(f"answer differs from gold result ({len(answer)} vs {len(rows)} rows)")
            if issues or args.only:
                problems += bool(issues)
                print(f"  q{i:<4d} {secs:7.1f}s  {'; '.join(issues) or 'ok'}  "
                      f"| {(r.get('question_english') or r.get('question') or '')[:60]}")
    print(f"\n{problems} question(s) with problems.")


if __name__ == "__main__":
    main()
