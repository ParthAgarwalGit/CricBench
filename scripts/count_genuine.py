#!/usr/bin/env python3
"""Count unique scored instances in a checkpoint JSONL file, or with --expected the
number of instances a complete run has."""

import argparse
import json
import logging

from cric_loader import load_cricbench
from run_eval import BENCHMARK_ALIASES, CRIC_FORMATS, load_config, output_stem


def _record_key(record: dict, benchmark: str):
    if benchmark == "bird":
        return record.get("question_id")
    return (
        record.get("base_question_id"),
        record.get("language"),
        record.get("variant_num"),
    )


def count_genuine(checkpoint_path: str, benchmark: str) -> int:
    try:
        rows = [json.loads(line) for line in open(checkpoint_path, encoding="utf-8") if line.strip()]
    except FileNotFoundError:
        return 0

    keys = {
        _record_key(row, benchmark)
        for row in rows
        # a response cut off before any text (all output tokens spent on reasoning) is
        # scored and never retried, so it counts as answered
        if (row.get("raw_response") or row.get("truncated")) and not row.get("error")
    }
    return len(keys)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", default=None)
    parser.add_argument("--model", default="claude-haiku-4-5")
    parser.add_argument(
        "--benchmark",
        choices=["bird", "ipl", "odi", "t20i", "test", *BENCHMARK_ALIASES],
        default="ipl",
    )
    parser.add_argument("--dk", action="store_true")
    parser.add_argument("--expected", action="store_true",
                        help="print the number of instances in the gold file instead (cricket formats)")
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()
    args.benchmark = BENCHMARK_ALIASES.get(args.benchmark, args.benchmark)

    if args.expected:
        if args.benchmark not in CRIC_FORMATS:
            parser.error("--expected needs a cricket format")
        logging.getLogger("cric_loader").setLevel(logging.WARNING)
        key = CRIC_FORMATS[args.benchmark]["gold_key"]
        print(len(load_cricbench(load_config(args.config)["paths"][key], "")))
        return

    # same file naming as run_eval.py
    suffix = "_dk" if args.dk else ""
    checkpoint = args.checkpoint
    if checkpoint is None:
        checkpoint = f"outputs/raw/{output_stem(args.model, args.benchmark, suffix)}.jsonl"

    print(count_genuine(checkpoint, args.benchmark))


if __name__ == "__main__":
    main()
