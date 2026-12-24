# data/

The CricBench gold datasets — natural-language questions (English + native-script,
code-mixed Hindi/Punjabi/Telugu) paired with hand-authored, validated gold SQL.

| Folder | Contents |
|--------|----------|
| [`full_datasets/`](full_datasets) | The complete benchmark: all 573 base questions, one file per format |
| [`test_gold_audit/`](test_gold_audit) | Audit of the Test gold SQL, and the old Test gold from before the audit |

| File | Format | Base questions | Instances | `db_id` |
|------|--------|:--------------:|:---------:|---------|
| `test.json` | Test cricket | 169 | 676 | `tests` |
| `odi.json`  | ODI          | 100 | 400 | `wc_db` |
| `t20i.json` | T20 International | 104 | 416 | `t20i.db` |
| `ipl.json`  | Indian Premier League | 200 | 922 | `ipl_db` |
| **Total**   | | **573** | **2,414** | |

An instance is one question in one language; IPL has extra code-mixed Hindi and
Telugu variants, so it has more than four instances per base question. A question marked `"excluded": true` is
skipped by the harness and keeps its position in the file: ODI question 11 is excluded as a duplicate of question 6,
so ODI is scored on 99 questions (396 instances).

## Test gold audit

[`test_gold_audit/gold_audit_test.md`](test_gold_audit/gold_audit_test.md) lists every Test question whose gold SQL has a
problem. `full_datasets/test.json` is the corrected Test gold: all 169 questions, 37 marked `"excluded": true`, 72 with
corrected SQL and 60 unchanged. 35 are excluded because they are unanswerable, tied or ambiguous, and Q8 and Q13 because
their corrected query returns no rows, which DMA would score as correct for any empty answer. Each entry has an `audit`
field with its status and problems. The Test results are scored on the 132 questions that are not excluded:
`scripts/cric_loader.py` skips the excluded entries, so the others keep their position in the file as `base_question_id`
(the same ids as in the published Test results).

`test_gold_audit/test_old_version.json` is the old Test gold from before the audit, in the same order. Result files
made before the move name the corrected gold by its earlier file name, `gold_dataset_test_audit_corrected.json`.

See the top-level [README](../README.md#json-format) for the record schema. Databases are built from
[Cricsheet](https://cricsheet.org) using the DDL in [`schemas/`](../schemas).
