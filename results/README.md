# results/

One folder per model, named after the model id (`agentic_gpt-6-luna/` holds the GPT-6 Luna agent's runs). Files whose name starts with `final_` are the final results; the others are raw run outputs.

## Final results

```
final_<format>_<model>[_agentic][_dk].json
```

| Part | Values |
|------|--------|
| `<format>` | `ipl`, `odi`, `t20i` or `test` |
| `<model>` | The model id, without any provider prefix (`gpt-6-luna`, not `openai/gpt-6-luna`) |
| `_agentic` | Run with the text2sql-framework agent |
| `_dk` | Schema + domain-knowledge prompt; without it, schema only |

Each file has the run settings, a `summary` (EX and DMA overall and per language) and one entry per instance in
`records`, with the gold and generated SQL and both scores. All of them use the same DMA rule
([`scripts/dma_eval.py`](../scripts/dma_eval.py)): the answer has to contain the gold result, and extra columns or a
different column order are accepted.

- **Test** is scored on the corrected gold, [`data/full_datasets/test.json`](../data/full_datasets/test.json) (audit in
  [`data/test_gold_audit/`](../data/test_gold_audit)): 132 questions, 528
  instances. [`final_test_summary.md`](final_test_summary.md) has the tables with confidence intervals and the settings
  of each run.
- **ODI, T20I and IPL** are scored on `data/full_datasets/`: 396, 416 and 922 instances (ODI question 11 is excluded as a
  duplicate of question 6).
- **ODI** for Claude Haiku 4.5, GPT-5.4 Mini and Qwen3-235B: run on 2026-12-24 and scored with `scripts/dma_eval.py`. The
  generation limits were not recorded.
- **ODI** for GPT-6.2 Sol, GPT-6 Luna (single call and agentic) and Claude Sonnet 5.5: the saved SQL was scored again with
  `scripts/dma_eval.py`. The original single-call files needed exactly the gold's columns in the gold's order, so their
  scores were 6 to 13 points lower. The schema-only single-call runs did not record token counts or generation limits.
- **T20I** final runs used the July 2026 `t20_I.db`, which `scripts/config.yaml` pins. The file now on Hugging Face adds
  `Matches.series_name` and `Matches.gender`; all other data is identical, and the scores are the same on both.
- **IPL:** some saved queries are cut at 500 characters and could not be executed. Their `source` is `stored` or
  `unscorable`, and the file's `metric` field explains how they count. This matters for GPT-5.4 Mini (637 of 922), whose
  IPL DMA is therefore a minimum. Qwen3-235B has 895 of the 922 IPL instances.
- **Settings differ between formats.** For example, the Test runs allow 16,000 output tokens and the T20I runs 4,096. The
  schema-only agent gets the schema in its prompt on Test, but has to look it up with its SQL tool on T20I. Compare
  formats with this in mind.

- **Claude Sonnet 5.5, schema only:** four answers (Test 89, 114 and 168, ODI 53, all English) ended in a stray closing
  code fence that the extractor used at the time left in the SQL, so they failed to run. They are scored on the SQL
  without the fence, as `scripts/sql_extractor.py` now extracts it.
- **SQLite version:** every saved query that can be executed was run again on SQLite 3.55.0 with its run's time limit, and 70
  answers that had failed now run, 11 of them correctly. 46 of the 70 fail on SQLite 3.46 because of the version, and 24
  are slow queries that finish within the limit on the machine used for the check. Eight answers saved as running (none of
  them correct) did not finish in time there and keep their saved result. See "SQLite version" in the main
  [`README.md`](../README.md).

## Raw run outputs

```
<model>[_agentic]_<format>[_dk].json
```

`scripts/run_eval.py` writes its records under `scripts/outputs/records/` with these names, so a finished run
can be copied into `results/<model>/` unchanged. `scripts/outputs/` itself is not tracked.

Test raw runs scored on the old, pre-audit Test gold (all 169 questions, 676 instances) are kept apart in
[`test_old_version/`](test_old_version), one folder per model: DeepSeek V4 Flash, and the Gemma 2 9B and Llama 3.1 8B
runs whose answers the `final_test_` files of those models re-score on the corrected gold.

**Do not compare scores stored in these files with the final results.** They need exactly the gold's columns in the gold's
order, and the cricket files were scored on other versions of the gold SQL. In many of them the saved SQL is cut at 500
characters.

Three record shapes occur:

| Shape | Identifying fields | Scored? |
|-------|--------------------|---------|
| Harness (`run_eval.py`) | `base_question_id`, `language`, `variant_num`, `extracted_sql`, `ex_correct`, `dma_correct` | Yes |
| Notebook | `id`, `language` (e.g. `Hindi 1`), `generated_sql`, `generated_answer`, `mode` | No |
| Pipeline | `format`, `base_id`, `lang_base`, `uid`, `generated_sql` | No |

BIRD files (`<model>_bird.json`) follow the BIRD dev schema (`question_id`, `db_id`, ...) plus the model's `generated_sql`
or per-item scores. The agent's IPL runs (`gpt-6-luna_agentic_ipl.jsonl`, `_ipl_dk.jsonl`) have one record per line.
`test_old_version/llama-3.1-8b-instruct/llama-3.1-8b-instruct_test.json.zip` is zipped because the JSON inside (79 MB) exceeds GitHub's recommended file
size.
