#!/usr/bin/env python3
"""
Summarize one scored run from run_eval.py: EX and DMA overall and per language,
with 95% cluster-bootstrap CIs over base questions (bootstrap_ci.bootstrap_metric,
settings from config.yaml), as reported in the paper.

Run from scripts/:
    python summarize_condition.py --model openai/gpt-6-luna --benchmark ipl --stratified
    python summarize_condition.py --records ../results/gpt6luna/gpt-6-luna_ipl_stratified.json

Prints a table and writes outputs/results/<model>_<format>[_stratified][_dk]_results.csv.
"""

import argparse
import csv
from pathlib import Path

from bootstrap_ci import bootstrap_metric, load_results
from cric_loader import load_cricbench
from run_eval import BENCHMARK_ALIASES, CRIC_FORMATS, _record_key, load_config, output_stem

LANGS = ["english", "hindi", "punjabi", "telugu"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--records", help="records file (default: outputs/records/<model>_<format>... from the flags)")
    ap.add_argument("--model", help="model slug as passed to run_eval.py --model-slug")
    ap.add_argument("--benchmark", default="ipl", choices=["bird", *CRIC_FORMATS, *BENCHMARK_ALIASES])
    ap.add_argument("--stratified", action="store_true")
    ap.add_argument("--dk", action="store_true")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    if not (args.records or args.model):
        ap.error("give --model (with the same flags as the run) or --records")

    cfg = load_config(args.config)
    boot = {k: cfg["bootstrap"][k] for k in ("n_resamples", "seed", "alpha")}
    benchmark = BENCHMARK_ALIASES.get(args.benchmark, args.benchmark)
    suffix = ("_stratified" if args.stratified else "") + ("_dk" if args.dk else "")
    outputs = Path(cfg["paths"]["outputs"])
    records_path = Path(args.records) if args.records else \
        outputs / "records" / f"{output_stem(args.model, benchmark, suffix)}.json"
    stem = records_path.stem

    # one record per instance, first occurrence wins (as run_eval)
    records, seen = [], set()
    for r in load_results(str(records_path)):
        if _record_key(r) not in seen:
            seen.add(_record_key(r))
            records.append(r)

    cluster = None if benchmark == "bird" else "base_question_id"
    groups = [("all", records)]
    if benchmark != "bird":
        groups += [(lang, [r for r in records if r.get("language") == lang]) for lang in LANGS]

    print(f"{records_path}  ({len(records)} instances)")
    if benchmark in CRIC_FORMATS and not args.records:
        gold_key = CRIC_FORMATS[benchmark]["stratified_gold_key" if args.stratified else "gold_key"]
        expected = len(load_cricbench(cfg["paths"][gold_key], ""))
        if len(records) != expected:
            print(f"WARNING: {len(records)} of {expected} instances scored; the run is incomplete "
                  f"(rerun run_eval.py with --resume)")
    if any("truncated" in r for r in records):
        n_cut = sum(1 for r in records if r.get("truncated"))
        print(f"{n_cut} of {len(records)} responses hit the output cap"
              + (" (cut off; consider raising codex.max_output_tokens / local.max_tokens in config.yaml)"
                 if n_cut else ""))
    if any("output_tokens" in r for r in records):
        avg = lambda k: sum(r.get(k) or 0 for r in records) / len(records)
        print(f"avg tokens per instance: {avg('input_tokens'):.0f} in, {avg('output_tokens'):.0f} out "
              f"({avg('reasoning_tokens'):.0f} of them reasoning)")
    print(f"95% CIs: cluster bootstrap over {'base questions' if cluster else 'items'}, "
          f"{boot['n_resamples']} resamples, seed {boot['seed']}\n")

    rows = []
    for name, g in groups:
        if not g:
            continue
        ex = bootstrap_metric(g, "ex_correct", cluster, **boot)
        dma = bootstrap_metric(g, "dma_correct", cluster, **boot)
        rows.append({
            "group": name, "n_instances": ex["n_items"], "n_base_questions": ex["n_clusters"],
            "ex": round(100 * ex["point_estimate"], 1),
            "ex_ci_low": round(100 * ex["ci_low"], 1), "ex_ci_high": round(100 * ex["ci_high"], 1),
            "dma": round(100 * dma["point_estimate"], 1),
            "dma_ci_low": round(100 * dma["ci_low"], 1), "dma_ci_high": round(100 * dma["ci_high"], 1),
        })

    print(f"{'group':<9} {'N':>5} {'base':>5}   {'EX % [95% CI]':<20} {'DMA % [95% CI]':<20}")
    for r in rows:
        print(f"{r['group']:<9} {r['n_instances']:>5} {r['n_base_questions']:>5}   "
              f"{r['ex']:>5.1f} [{r['ex_ci_low']:.1f}, {r['ex_ci_high']:.1f}]".ljust(42)
              + f"{r['dma']:>5.1f} [{r['dma_ci_low']:.1f}, {r['dma_ci_high']:.1f}]")

    out = outputs / "results" / f"{stem}_results.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
