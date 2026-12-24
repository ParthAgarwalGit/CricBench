# data/

The CricBench gold datasets — natural-language questions (English + native-script,
code-mixed Hindi/Punjabi/Telugu) paired with hand-authored, validated gold SQL.

| Folder | Contents |
|--------|----------|
| [`full_datasets/`](full_datasets) | The complete benchmark: all 573 base questions, one file per format |
| [`stratified_datasets/`](stratified_datasets) | Half of each format's questions, for cheaper runs |
| [`test_gold_audit/`](test_gold_audit) | Audit of the Test gold SQL, and the corrected gold that the Test results use |

| File | Format | Base questions (full) | Base questions (stratified) | Instances (full) | Instances (stratified) | `db_id` |
|------|--------|:---------------------:|:---------------------------:|:----------------:|:----------------------:|---------|
| `test.json` | Test cricket | 169 | 85 | 676 | 340 | `tests` |
| `odi.json`  | ODI          | 100 | 50 | 400 | 200 | `wc_db` |
| `t20i.json` | T20 International | 104 | 52 | 416 | 208 | `t20i.db` |
| `ipl.json`  | Indian Premier League | 200 | 100 | 922 | 463 | `ipl_db` |
| **Total**   | | **573** | **287** | **2,414** | **1,211** | |

An instance is one question in one language; IPL has extra code-mixed Hindi and
Telugu variants, so it has more than four instances per base question.

## Test gold audit

[`test_gold_audit/gold_audit_test.md`](test_gold_audit/gold_audit_test.md) lists every Test question whose gold SQL has a
problem. `gold_dataset_test_audit_corrected.json` has all 169 questions in the order of `full_datasets/test.json`: 74 with
corrected SQL, 60 unchanged, and 35 marked `"excluded": true` because they are unanswerable, tied or ambiguous. The Test
results are scored on the 134 questions that are not excluded. The harness does not read the `excluded` field, so leave
those entries out if you point `test_gold` in `scripts/config.yaml` to a copy of this file.

## Stratified subsets

Each file in `stratified_datasets/` is a subset of the file with the same name in
`full_datasets/`. Records are copied unchanged: same fields, gold SQL, answers and
language variants.

Each format is sampled to half on its own, stratified on the SQL feature
categories computed by
[`scripts/classify_sql_features.py`](../scripts/classify_sql_features.py)
(Aggregation, Top-N, Subquery / CTE, HAVING filter, Window function; Table 2 of the
paper). Each stratum is one combination of these features, and questions are drawn
from it in proportion to its size, using the same sampler as the BIRD subset
(`bird_loader.stratified_sample_bird`, seed 42). Every feature's share in a subset is
within 2 percentage points of its share in the full format (the manifest lists each).

To rebuild the subsets after a change to the full files, run from the repo root:

```
python scripts/stratify_datasets.py
```

It writes the four files and `manifest_stratified_seed42.json`. The evaluation
harness numbers base questions by their position in the file, so the same question
has a different `base_question_id` in a stratified file than in the full one. The
manifest's `full_index_of_stratified` maps each position in a stratified file back
to its position in the full file.

Scores on the stratified subsets are not directly comparable with scores on the full
datasets; compare models only within the same version.

See the top-level [README](../README.md#json-format) for the record schema. Databases are built from
[Cricsheet](https://cricsheet.org) using the DDL in [`schemas/`](../schemas).
