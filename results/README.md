# results/

**Raw model outputs**, kept for transparency and to illustrate the format the
evaluation harness consumes. One folder per model.

## File names

Every file is named

```
<model>_<format>[_stratified][_dk].json
```

| Part | Values |
|------|--------|
| `<model>` | The model id, without any provider prefix (`gpt-6-luna`, not `openai/gpt-6-luna`) |
| `<format>` | `ipl`, `odi`, `t20i`, `test`, or `bird` |
| `_stratified` | Run on the stratified ~50% subset in `data/stratified_datasets/` |
| `_dk` | Schema + domain-knowledge prompt; without it, schema-only |

For example, `gpt-6-luna_ipl_stratified.json` is GPT-6 Luna on the stratified IPL
subset with the schema-only prompt. `scripts/run_eval.py` writes its records under
`scripts/outputs/records/` with exactly these names, so a finished run is copied into
`results/<model>/` unchanged. `scripts/outputs/` itself is not tracked.

`llama3.1/llama-3.1-8b-instruct_test.json.zip` is zipped because the JSON inside
(79 MB) exceeds GitHub's recommended file size.

## Record formats

The output formats differ because runs were made at different stages, through
different interfaces (CLI clients, API keys, notebooks). Three record shapes occur:

| Shape | Identifying fields | Scored? |
|-------|--------------------|---------|
| Harness (`run_eval.py`) | `base_question_id`, `language`, `variant_num`, `extracted_sql`, `ex_correct`, `dma_correct` | Yes |
| Notebook | `id`, `language` (e.g. `Hindi 1`), `generated_sql`, `generated_answer`, `mode` | No: re-score `generated_sql` |
| Pipeline | `format`, `base_id`, `lang_base`, `uid`, `generated_sql` | No: re-score `generated_sql` |

BIRD files follow the BIRD dev schema (`question_id`, `db_id`, ...) plus the model's
`generated_sql` or per-item scores.
