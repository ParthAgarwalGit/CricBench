# data/

The CricBench gold datasets — natural-language questions (English + native-script,
code-mixed Hindi/Punjabi/Telugu) paired with hand-authored, validated gold SQL.

The data comes in two versions, each with one file per format:

| Folder | Contents |
|--------|----------|
| [`full_datasets/`](full_datasets) | The complete benchmark: all 630 base questions |
| [`stratified_datasets/`](stratified_datasets) | A stratified ~50% subset of each format, used for the frontier-model runs |

| File | Format | Base questions (full) | Base questions (stratified) | Instances (full) | Instances (stratified) | `db_id` |
|------|--------|:---------------------:|:---------------------------:|:----------------:|:----------------------:|---------|
| `test.json` | Test cricket | 169 | 85 | 676 | 340 | `tests` |
| `odi.json`  | ODI          | 100 | 50 | 400 | 200 | `wc_db` |
| `t20i.json` | T20 International | 161 | 81 | 644 | 324 | `t20i.db` |
| `ipl.json`  | Indian Premier League | 200 | 100 | 922 | 467 | `ipl_db` |
| **Total**   | | **630** | **316** | **2,642** | **1,331** | |

An instance is one question in one language; IPL has extra code-mixed Hindi and
Telugu variants, so it has more than four instances per base question.

## Stratified subsets

Each file in `stratified_datasets/` is a subset of the file with the same name in
`full_datasets/`. Records are copied unchanged: same fields, gold SQL, answers and
language variants.

Each format is sampled to about half on its own, stratified on the SQL feature
categories computed by
[`scripts/classify_sql_features.py`](../scripts/classify_sql_features.py)
(Aggregation, Top-N, Subquery / CTE, HAVING filter, Window function; Table 2 of the
paper). Each stratum is one combination of these features, and questions are drawn
from it in proportion to its size, using the same sampler as the BIRD subset
(`bird_loader.stratified_sample_bird`, seed 42). Every feature's share in a subset is
within 1.5 percentage points of its share in the full format, except Subquery / CTE
in ODI (44% vs 40%, i.e. two questions out of 50).

To regenerate the subsets, run from the repo root:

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
[Cricsheet](https://cricsheet.org) via [`scripts/ingest.py`](../scripts/ingest.py)
using the DDL in [`schemas/`](../schemas).
