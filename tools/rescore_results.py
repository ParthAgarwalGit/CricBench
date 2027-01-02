#!/usr/bin/env python3
"""
Rerun the saved SQL of every final result file against the pinned databases and compare the
verdicts (EX and DMA) with the saved ones.

1. Each distinct query runs once with its normal time limit, several at a time.
2. Test queries that time out get the 300 s retry (not Gemma 2 9B and Llama 3.1 8B, which
   have a single 20 s limit).
3. Every query whose verdict differs from a saved one is run again on its own, so that other
   queries cannot slow it down. That last run counts.

Each file is also checked for instances of its format that it leaves out, duplicate records,
gold SQL that differs from the dataset, and a summary that does not match its records. Saved
verdicts of IPL records marked "stored" or "unscorable" are skipped and counted, because their
full SQL was not saved.

Usage (needs the SQLite version in README.md, pyyaml and huggingface_hub; about 260 MB of
databases are downloaded on first use):
    python tools/rescore_results.py                          # all files, report only
    python tools/rescore_results.py --files "results/*/final_odi_*.json"
    python tools/rescore_results.py --write                  # also save the corrected verdicts
    python tools/update_tables.py --write                    # then update the published tables

A full run takes several hours. Finished queries are kept in --cache, so an interrupted run
continues where it stopped. A query saved as executed that only times out here is reported and
never changed: a slower machine is no evidence that the answer fails.
"""

import argparse
import glob
import hashlib
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from cric_loader import load_cricbench  # noqa: E402
from db_exec import execute_sql, require_sqlite  # noqa: E402
from dma_eval import dma_match  # noqa: E402

GOLD_LIMIT = 300
SINGLE_LIMIT_MODELS = ("gemma-2-9b-it", "llama-3.1-8b-instruct")
_gold = {}


def limits(fmt: str, model: str) -> tuple:
    """The time limits in seconds, first attempt and retries, that a run is scored with."""
    if fmt == "test" and model not in SINGLE_LIMIT_MODELS:
        return (60, 300)
    return (20,)


def score(job):
    """Run one query. Returns its cache key and {ex, dma, seconds, timed_out}."""
    key, db, gold_sql, sql, limit = job
    start = time.monotonic()
    rows = execute_sql(db, sql, timeout_sec=limit) if sql.strip() else None
    seconds = time.monotonic() - start
    dma = 0
    if rows is not None:
        if (db, gold_sql) not in _gold:
            _gold[db, gold_sql] = execute_sql(db, gold_sql, timeout_sec=GOLD_LIMIT)
        if _gold[db, gold_sql] is None:
            raise RuntimeError(f"Gold query failed: {gold_sql[:200]}")
        dma = int(dma_match(_gold[db, gold_sql], rows))
    return key, {"ex": int(rows is not None), "dma": dma, "seconds": round(seconds, 2),
                 "timed_out": rows is None and seconds >= limit}


class Cache:
    """Finished runs, one JSON line each. Changed scoring code gives new keys."""

    def __init__(self, path):
        self.path, self.runs = Path(path), {}
        code = b"".join((SCRIPTS / f).read_bytes() for f in ("db_exec.py", "dma_eval.py"))
        self.version = hashlib.sha256(code).hexdigest()
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    key, run = json.loads(line)
                except ValueError:  # a line cut off by an interruption
                    continue
                self.runs[key] = run

    def key(self, *parts) -> str:
        return hashlib.sha256(json.dumps([self.version, *parts]).encode()).hexdigest()

    def run(self, jobs, workers: int, label: str) -> None:
        jobs = [j for j in {j[0]: j for j in jobs}.values() if j[0] not in self.runs]
        print(f"{label}: {len(jobs)} queries to run", flush=True)
        if not jobs:
            return
        start = time.monotonic()
        with open(self.path, "a", encoding="utf-8") as out, Pool(workers) as pool:
            for n, (key, run) in enumerate(pool.imap_unordered(score, jobs), 1):
                self.runs[key] = run
                out.write(json.dumps([key, run]) + "\n")
                out.flush()
                if n % 500 == 0 or n == len(jobs):
                    print(f"  {n}/{len(jobs)} after {time.monotonic() - start:.0f} s", flush=True)


def read_result(path):
    """The parsed file and a function that writes it back in the same layout."""
    raw = Path(path).read_bytes().decode("utf-8")
    data = json.loads(raw)
    for indent in (1, 2, None):
        for end in ("", "\n"):
            if json.dumps(data, ensure_ascii=False, indent=indent) + end == raw:
                return data, lambda: Path(path).write_bytes(
                    (json.dumps(data, ensure_ascii=False, indent=indent) + end).encode("utf-8"))
    raise ValueError(f"{path}: unknown JSON layout")


def percent(records, field) -> float:
    return round(100 * sum(r[field] for r in records) / len(records), 2)


def summary_scores(records) -> dict:
    """EX and DMA overall (key None) and per language."""
    groups = {None: records}
    for r in records:
        groups.setdefault(r["language"], []).append(r)
    return {g: {"EX": percent(rs, "ex_correct"), "DMA": percent(rs, "dma")} for g, rs in groups.items()}


def instance(record) -> tuple:
    """(question, language, variant) of a record or a dataset instance; a single variant is 1."""
    return record["base_question_id"], record["language"], record.get("variant_num") or 1


def file_problems(data, gold, expected=()) -> list:
    """expected: the instances of the format, as instance() gives them."""
    records, summary, problems = data["records"], data["summary"], []
    if len({instance(r) for r in records}) != len(records):
        problems.append("duplicate records")
    missing = sorted(set(expected) - {instance(r) for r in records}, key=str)
    if missing:
        shown = ", ".join(f"{q} {lang} {v}" for q, lang, v in missing[:30])
        problems.append(f"{len(missing)} of {len(expected)} instances missing: {shown}{' ...' if len(missing) > 30 else ''}")
    unscored = sum(r.get("source") in ("stored", "unscorable") for r in records)
    if unscored:
        problems.append(f"{unscored} answers not executed (source stored or unscorable)")
    wrong = {r["base_question_id"] for r in records if r["gold_sql"] != gold.get(r["base_question_id"])}
    if wrong:
        problems.append(f"gold SQL differs from the dataset for questions {sorted(wrong)}")
    if summary["n"] != len(records):
        problems.append("summary n differs from the number of records")
    for group, scores in summary_scores(records).items():
        saved = summary if group is None else summary["by_language"].get(group, {})
        if any(abs(saved.get(k, -1) - v) > 0.0051 for k, v in scores.items()):
            problems.append(f"summary scores differ from the records ({group or 'overall'})")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--files", nargs="+", default=[str(ROOT / "results/*/final_*.json")], help="paths or patterns")
    ap.add_argument("--workers", type=int, default=3, help="queries at a time in steps 1 and 2; "
                    "stay below the number of CPU cores (default 3)")
    ap.add_argument("--cache", default=str(SCRIPTS / "outputs/rescore_cache.jsonl"))
    ap.add_argument("--config", default=str(SCRIPTS / "config.yaml"))
    ap.add_argument("--write", action="store_true", help="save corrected verdicts and summaries")
    args = ap.parse_args()
    require_sqlite()
    from run_eval import CRIC_FORMATS, load_config, resolve_db_path

    paths = load_config(args.config)["paths"]
    files = sorted({f for pattern in args.files for f in glob.glob(pattern)})
    if not files:
        raise SystemExit("No result files match --files.")
    Path(args.cache).parent.mkdir(parents=True, exist_ok=True)
    cache, gold, expected, dbs, results = Cache(args.cache), {}, {}, {}, []
    for path in files:
        fmt = Path(path).name.split("_")[1]
        if fmt not in gold:
            entry = CRIC_FORMATS[fmt]
            gold_path = SCRIPTS / paths[entry["gold_key"]]
            questions = json.loads(gold_path.read_text(encoding="utf-8"))
            gold[fmt] = {q["base_question_id"]: q["query"] for q in questions}
            expected[fmt] = {instance(i) for i in load_cricbench(str(gold_path), "")}
            db = paths[entry["db_key"]]
            dbs[fmt] = resolve_db_path(db if db.startswith("hf://") else str(SCRIPTS / db))
        data, save = read_result(path)
        results.append((path, fmt, data, save, limits(fmt, data["model"])))

    def job(fmt, record, limit, alone=False):
        qid, sql = record["base_question_id"], record["generated_sql"] or ""
        gold_sql = gold[fmt][qid]
        return cache.key(fmt, gold_sql, sql, limit, alone), dbs[fmt], gold_sql, sql, limit

    todo = [(fmt, r, lim) for _, fmt, data, _, lim in results for r in data["records"]
            if r.get("source") not in ("stored", "unscorable") and r["base_question_id"] in gold[fmt]]

    def verdict(fmt, record, lim):
        """The run that counts: alone, else the last attempt that was made."""
        for limit, alone in ((lim[-1], True), *((x, False) for x in reversed(lim))):
            run = cache.runs.get(job(fmt, record, limit, alone)[0])
            if run:
                return run

    def differs(fmt, record, lim):
        run = verdict(fmt, record, lim)
        return (run["ex"], run["dma"]) != (record["ex_correct"], record["dma"])

    cache.run([job(f, r, lim[0]) for f, r, lim in todo], args.workers, "1. normal limit")
    cache.run([job(f, r, lim[1]) for f, r, lim in todo if len(lim) > 1 and verdict(f, r, lim[:1])["timed_out"]],
              args.workers, "2. 300 s retry")
    cache.run([job(f, r, lim[-1], alone=True) for f, r, lim in todo if differs(f, r, lim)], 1, "3. one at a time")

    corrected = kept = skipped = 0
    for path, fmt, data, save, lim in results:
        changes, records = [], data["records"]
        for problem in file_problems(data, gold[fmt], expected[fmt]):
            print(f"{path}: {problem}")
        for r in records:
            if r.get("source") in ("stored", "unscorable") or r["base_question_id"] not in gold[fmt]:
                skipped += 1
                continue
            if not differs(fmt, r, lim):
                continue
            run = verdict(fmt, r, lim)
            what = (f"question {r['base_question_id']} {r['language']}: saved EX {r['ex_correct']} DMA {r['dma']}, "
                    f"now EX {run['ex']} DMA {run['dma']} ({run['seconds']} s)")
            if run["timed_out"]:
                kept += 1
                changes.append(what + ", timed out here, kept as saved")
                continue
            corrected += 1
            changes.append(what)
            r["ex_correct"], r["dma"] = run["ex"], run["dma"]
        if changes:
            print(path, *changes, sep="\n    ")
        scores = summary_scores(records)
        before = {k: data["summary"][k] for k in ("EX", "DMA")}
        if scores[None] != before:
            print(f"    summary {before} -> {scores[None]}")
        data["summary"].update(scores.pop(None))
        for language, values in scores.items():
            data["summary"]["by_language"].setdefault(language, {}).update(values)
        if args.write:
            save()
    print(f"\n{len(results)} files, {len(todo)} answers rerun, {skipped} skipped; {corrected} verdicts differ"
          f"{' (saved)' if args.write else ''}, {kept} timed out here and were kept.")


if __name__ == "__main__":
    main()
