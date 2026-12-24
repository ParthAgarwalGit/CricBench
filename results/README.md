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
- **ODI** for GPT-6.2 Sol, GPT-6 Luna (single call and agentic) and Claude Sonnet 5.5: the saved SQL was scored again with
  `scripts/dma_eval.py`. The original single-call files needed exactly the gold's columns in the gold's order, so their
  scores were 6 to 13 points lower. The schema-only single-call runs did not record token counts or generation limits.
  These runs were made by [prishasinghal1](https://github.com/prishasinghal1); the original files are in pull requests
  [#7](https://github.com/ParthAgarwalGit/CricBench/pull/7), [#8](https://github.com/ParthAgarwalGit/CricBench/pull/8), [#9](https://github.com/ParthAgarwalGit/CricBench/pull/9) and [#10](https://github.com/ParthAgarwalGit/CricBench/pull/10).
- **T20I** final runs used the database version without `Matches.series_name` and `Matches.gender`. The hosted
  `t20_I.db` now has both columns, so a new run shows the model a slightly different schema.
- **IPL:** some saved queries are cut at 500 characters and could not be executed. Their `source` is `stored` or
  `unscorable`, and the file's `metric` field explains how they count. This matters for GPT-5.4 Mini (637 of 922), whose
  IPL DMA is therefore a minimum. Qwen3-235B has 895 of the 922 IPL instances.
- **Settings differ between formats.** For example, the Test runs allow 16,000 output tokens and the T20I runs 4,096. The
  schema-only agent gets the schema in its prompt on Test, but has to look it up with its SQL tool on T20I. Compare
  formats with this in mind.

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
