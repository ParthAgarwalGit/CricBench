"""
Builds data/stratified_datasets/ from data/full_datasets/: half of each
format's questions, stratified on the SQL feature categories of Table 2.
Test is drawn from the corrected gold in data/test_gold_audit/, without the
questions it marks "excluded" (134 of 169).

- Stratum = the combination of features a gold query has, from
  classify_sql_features.py (Aggregation, Top-N, Subquery / CTE, HAVING, Window).
- Sampling = bird_loader.stratified_sample_bird (proportional allocation, seed 42),
  the same sampler used for the BIRD N=400 subset.
- Records are copied unchanged and kept in their original order.

cric_loader uses a record's position in the file as base_question_id, so ids in a
stratified file differ from the full file. The manifest maps each stratified
position back to its position in the source file.

Usage (from the repo root):
    python scripts/stratify_datasets.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bird_loader import stratified_sample_bird
from classify_sql_features import CONJUNCTIVE_FEATURES, FEATURE_PATTERNS, has_feature
from cric_loader import load_cricbench

FORMATS = ("test", "odi", "t20i", "ipl")
SEED = 42
# Formats whose source is not <full_dir>/<format>.json
SOURCES = {"test": "data/test_gold_audit/gold_dataset_test_audit_corrected.json"}


def features(query: str) -> tuple:
    return tuple(has_feature(query, p, n in CONJUNCTIVE_FEATURES) for n, p in FEATURE_PATTERNS.items())


def main(full_dir: str = "data/full_datasets", out_dir: str = "data/stratified_datasets") -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"seed": SEED, "sampler": "bird_loader.stratified_sample_bird",
                "stratify_by": "SQL feature combination (classify_sql_features.py)", "formats": {}}

    for fmt in FORMATS:
        src = Path(SOURCES.get(fmt, Path(full_dir) / f"{fmt}.json"))
        records = json.loads(src.read_text(encoding="utf-8"))
        # Positions in the source file of the questions that are scored
        usable = [i for i, r in enumerate(records) if not r.get("excluded")]
        n = (len(usable) + 1) // 2
        tagged = {i: {"question_id": i, "features": features(records[i].get("query") or records[i].get("sql") or "")}
                  for i in usable}
        _, kept = stratified_sample_bird(list(tagged.values()), n_samples=n, stratify_by="features", seed=SEED)
        kept = sorted(int(i) for i in kept)
        if len(kept) != n or len(set(kept)) != n:
            raise RuntimeError(f"{fmt}: expected {n} distinct records, got {len(set(kept))}")

        dst = out / f"{fmt}.json"
        dst.write_text(json.dumps([records[i] for i in kept], indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8", newline="\n")

        pct = lambda ids: [round(100 * sum(tagged[i]["features"][k] for i in ids) / len(ids), 1)
                           for k in range(len(FEATURE_PATTERNS))]
        full_pct, sub_pct = pct(usable), pct(kept)
        manifest["formats"][fmt] = {
            "source": src.as_posix(),
            "full_base_questions": len(usable),
            "stratified_base_questions": n,
            "full_instances": len(load_cricbench(str(src), "")),
            "stratified_instances": len(load_cricbench(str(dst), "")),
            "full_index_of_stratified": kept,
            "feature_pct_full_vs_stratified": {
                name: [f, s] for name, f, s in zip(FEATURE_PATTERNS, full_pct, sub_pct)},
        }
        m = manifest["formats"][fmt]
        print(f"{fmt:5s} {n:4d}/{len(usable):<4d} base, {m['stratified_instances']:4d}/{m['full_instances']:<4d} "
              f"instances, max feature gap {max(abs(f - s) for f, s in zip(full_pct, sub_pct)):.1f} pts")

    (out / "manifest_stratified_seed42.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                         encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
