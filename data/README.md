# data/

[`full_datasets/`](full_datasets) holds the CricBench gold datasets: natural-language questions (English and
native-script, code-mixed Hindi, Punjabi and Telugu) paired with gold SQL, one file per format.

| File | Format | Base questions | Instances | Scored questions | Scored instances | `db_id` |
|------|--------|:--------------:|:---------:|:----------------:|:----------------:|---------|
| `test.json` | Test cricket | 169 | 676 | 132 | 528 | `tests` |
| `odi.json`  | ODI          | 100 | 400 | 99 | 396 | `wc_db` |
| `t20i.json` | T20 International | 104 | 416 | 104 | 416 | `t20i.db` |
| `ipl.json`  | Indian Premier League | 200 | 922 | 200 | 922 | `ipl_db` |
| **Total**   | | **573** | **2,414** | **535** | **2,262** | |

An instance is one question in one language. IPL has extra code-mixed Hindi and Telugu variants, so it has more than
four instances per base question.

Questions marked `"excluded": true` are not scored; `excluded_reason` says why. They keep their place in the file, because
a question's position is its `base_question_id`.

See the top-level [README](../README.md#json-format) for the record fields and the [databases](../README.md#databases).
