# data/

[`full_datasets/`](full_datasets) holds the CricBench gold datasets: natural-language questions (English and
native-script, code-mixed Hindi, Punjabi and Telugu) paired with gold SQL, one file per format.

| File | Format | Base questions | Instances | `db_id` |
|------|--------|:--------------:|:---------:|---------|
| `test.json` | Test cricket | 132 | 528 | `tests` |
| `odi.json`  | ODI          | 99 | 396 | `wc_db` |
| `t20i.json` | T20 International | 104 | 416 | `t20i.db` |
| `ipl.json`  | Indian Premier League | 200 | 922 | `ipl_db` |
| **Total**   | | **535** | **2,262** | |

An instance is one question in one language. IPL has extra code-mixed Hindi and Telugu variants, so it has more than
four instances per base question.

A question's position in the file is its `base_question_id`. Entries marked `"excluded": true` are not part of the
benchmark and are not counted above; the harness skips them.

See the top-level [README](../README.md#json-format) for the record fields and the [databases](../README.md#databases).
