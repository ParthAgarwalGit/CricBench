# results/

One folder per model, named after the model id. `agentic_gpt-6-luna/` holds the GPT-6 Luna agent's runs. The scores are
in the main [README](../README.md#results), and [`final_test_summary.md`](final_test_summary.md) has the Test tables with
confidence intervals and the settings of each run.

## Final results

```
final_<format>_<model>[_agentic][_high][_dk].json
```

| Part | Values |
|------|--------|
| `<format>` | `ipl`, `odi`, `t20i` or `test` |
| `<model>` | The model id, without any provider prefix (`gpt-6-luna`, not `openai/gpt-6-luna`) |
| `_agentic` | Run with the text2sql-framework agent |
| `_high` | Run at reasoning effort high (GPT-5.4 Mini on Test and ODI) |
| `_dk` | Schema + domain-knowledge prompt; without it, schema only |

Each file has the run settings, a `summary` (EX and DMA overall and per language) and one entry per instance in
`records`, with the question, the gold SQL, the model's SQL and both scores. DMA follows
[`scripts/dma_eval.py`](../scripts/dma_eval.py): the answer has to contain the gold result, and extra columns or a different
column order are accepted.

- **Settings differ between formats**, so compare models within a format. The `setting` field lists what was recorded for
  each run.
- **IPL files** have two more fields per record. `source` says whether the score comes from running the SQL (`executed`)
  or, for SQL that was saved in shortened form, from the score set at run time (`stored`) or counts as wrong
  (`unscorable`). `reextracted` marks answers that began with prose, where the SQL starts at the first `SELECT` or `WITH`
  line.
- **Gemma 2 9B and Llama 3.1 8B** ran with a limit of 512 output tokens on ODI, T20I and IPL DK. Answers that reached it
  are scored like any other; `truncated` marks them in the ODI and T20I files.
- **GPT-5.4 Mini on IPL** has 637 answers that are `stored` or `unscorable`, so its score is a minimum.
- **Qwen3-235B on IPL** has 895 of the 922 instances.

## BIRD

`<model>_bird.json` holds the same models' runs on the BIRD dev set, for comparison. The records follow the BIRD fields
(`question_id`, ...) with the generated SQL, scores or both. BIRD scores need exactly the gold's columns in the gold's order,
so do not compare them with the CricBench scores.
