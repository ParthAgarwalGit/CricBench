#!/usr/bin/env python3
"""
Reuse a finished stratified run as the start of a full-dataset run.

A record is keyed by its question's position in the file it was run on, and positions
in a stratified file differ from the full file (stratified question 3 is not full
question 3). So renaming *_stratified files and running --resume would skip the wrong
questions and keep scores for questions that were never asked. This script renumbers
the records instead, matching each base question by its English text, and writes them
as the full run's checkpoint:

    outputs/raw/<model>_<format>[_dk].jsonl

Then `run_eval.py ... --resume` (same model, client and settings, without --stratified)
asks only the questions the stratified run did not cover.

With --agentic it converts an agentic_eval.py run instead:
    outputs/agentic/<model>_<format>_stratified[_dk][_schema]/agentic_records.jsonl
 -> outputs/agentic/<model>_<format>[_dk][_schema]/agentic_records.jsonl
and `agentic_eval.py` without --stratified, with --limit 0, continues from there (it
always resumes). Its comparison needs the full non-agentic run to be finished first.

A record is dropped, and so asked again by --resume, when its question in that language,
or its gold SQL, differs between the stratified file the run used and the current full
file (corrected after the run), or when the question was removed.

--used must be the stratified gold file the run was made on. Records do not store the
question text, so with the wrong file questions would be matched wrongly or changed gold
SQL would go unnoticed. For runs made before the dataset update of 20 Dec 2026 (commit
5f28bc2), get the old file from git, from the repo root:
    git show 440bfa5:data/stratified_datasets/odi.json > scripts/odi_stratified_used.json
For IPL the old and new stratified files differ only in the unused "answer" field, so
the current file is fine for IPL runs from either date.

Usage (from scripts/):
    python stratified_to_full.py --benchmark ipl --model openai/gpt-6.2-sol --used ../data/stratified_datasets/ipl.json
    python stratified_to_full.py --benchmark ipl --model openai/gpt-6.2-sol --dk --used ../data/stratified_datasets/ipl.json
    python run_eval.py --client codex --benchmark ipl --model-slug openai/gpt-6.2-sol --resume

    python stratified_to_full.py --agentic --benchmark ipl --model anthropic/claude-sonnet-5.5 --dk --used ../data/stratified_datasets/ipl.json
    python agentic_eval.py --model anthropic/claude-sonnet-5.5 --dk --limit 0
"""

import argparse
import json
import logging
from pathlib import Path

from bootstrap_ci import load_results
from cric_loader import load_cricbench
from run_eval import BENCHMARK_ALIASES, CRIC_FORMATS, _record_key, load_config, output_stem

KEY = ("base_question_id", "language", "variant_num")


def english(record: dict) -> str:
    return record.get("question_english") or record.get("question")


def instances(path: str) -> dict:
    return {(i["base_question_id"], i["language"], i.get("variant_num")): i for i in load_cricbench(path, "")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", required=True, choices=[*CRIC_FORMATS, *BENCHMARK_ALIASES])
    ap.add_argument("--model", required=True, help="the --model-slug the stratified run used")
    ap.add_argument("--dk", action="store_true", help="convert the *_stratified_dk run")
    ap.add_argument("--agentic", action="store_true", help="convert an agentic_eval.py run")
    ap.add_argument("--agentic-schema", action="store_true",
                    help="with --agentic: the run made with --agentic-schema (folder ending _schema)")
    ap.add_argument("--used", required=True,
                    help="the stratified gold file the run was made on (see above for older runs)")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()
    logging.getLogger("cric_loader").setLevel(logging.WARNING)

    benchmark = BENCHMARK_ALIASES.get(args.benchmark, args.benchmark)
    cfg, fmt = load_config(args.config), CRIC_FORMATS[benchmark]
    outputs, dk = Path(cfg["paths"]["outputs"]), "_dk" if args.dk else ""
    used_path = args.used
    full_path = cfg["paths"][fmt["gold_key"]]

    if args.agentic_schema and not args.agentic:
        raise SystemExit("--agentic-schema only applies with --agentic")
    src_stem, dst_stem = (output_stem(args.model, benchmark, s + dk) for s in ("_stratified", ""))
    if args.agentic:
        tag = "_schema" if args.agentic_schema else ""
        src = outputs / "agentic" / f"{src_stem}{tag}" / "agentic_records.jsonl"
        if not src.is_file():
            raise SystemExit(f"No stratified agentic run found: {src}")
        dst = outputs / "agentic" / f"{dst_stem}{tag}" / "agentic_records.jsonl"
    else:
        src = outputs / "records" / f"{src_stem}.json"
        if not src.is_file():
            src = outputs / "raw" / f"{src_stem}.jsonl"
        if not src.is_file():
            raise SystemExit(f"No stratified run found: outputs/records/{src_stem}.json or outputs/raw/{src_stem}.jsonl")
        dst = outputs / "raw" / f"{dst_stem}.jsonl"
    if dst.exists():
        raise SystemExit(f"{dst} already exists. Move it away first; this script does not merge runs.")

    used = json.loads(Path(used_path).read_text(encoding="utf-8"))
    full = json.loads(Path(full_path).read_text(encoding="utf-8"))
    full_pos = {english(r): i for i, r in enumerate(full)}
    if len(full_pos) != len(full):
        raise SystemExit(f"{full_path}: two questions share the same English text; cannot match by text")
    used_inst, full_inst = instances(used_path), instances(full_path)

    seen, out = set(), []
    dropped = {"question removed from the dataset": 0,
               "question text changed (asked again on --resume)": 0,
               "gold SQL changed (asked again on --resume)": 0}
    for r in load_results(str(src)):
        if _record_key(r) in seen:  # first occurrence wins, as in run_eval
            continue
        seen.add(_record_key(r))
        bid = r["base_question_id"]
        if bid >= len(used):
            raise SystemExit(f"{src} has base_question_id {bid}, but {used_path} has only {len(used)} "
                             f"questions: pass the stratified file this run used with --used")
        j = full_pos.get(english(used[bid]))
        old = used_inst.get((bid, r["language"], r["variant_num"]))
        new = full_inst.get((j, r["language"], r["variant_num"]))
        if j is None or old is None or new is None:
            dropped["question removed from the dataset"] += 1
        elif old["question"] != new["question"]:
            dropped["question text changed (asked again on --resume)"] += 1
        elif old["gold_sql"] != new["gold_sql"]:
            dropped["gold SQL changed (asked again on --resume)"] += 1
        else:
            out.append({**r, "base_question_id": j})

    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f:
        for r in sorted(out, key=lambda r: (r["base_question_id"], r["language"], r["variant_num"] or 0)):
            f.write(json.dumps(r) + "\n")
    print(f"{src.name}: {len(seen)} records -> {len(out)} written to {dst}")
    for reason, n in dropped.items():
        if n:
            print(f"  dropped {n}: {reason}")
    print(f"Full {benchmark}: {len(full_inst)} instances, {len(full_inst) - len(out)} left to run.")
    if args.agentic:
        print(f"Next (after the full non-agentic run): python agentic_eval.py --model {args.model} "
              f"--benchmark {benchmark}{' --dk' if args.dk else ''}"
              f"{' --agentic-schema' if args.agentic_schema else ''} --limit 0")
    else:
        print(f"Next: python run_eval.py --client <same client> --benchmark {benchmark} "
              f"--model-slug {args.model}{' --dk' if args.dk else ''} --resume")


if __name__ == "__main__":
    main()