# results/

One folder per model, named after the model id. `agentic_gpt-6-luna/` holds the GPT-6 Luna agent's runs. The scores are
in the main [README](../README.md#results), and [`final_test_summary.md`](final_test_summary.md) has the Test tables with
confidence intervals and the settings of each run.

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
`records`, with the generated SQL and both scores. DMA follows [`scripts/dma_eval.py`](../scripts/dma_eval.py): the answer
has to contain the gold result, and extra columns or a different column order are accepted.

Keep these points in mind when you compare scores:

- **Settings differ between formats.** For example, the Test runs allow 16,000 output tokens and the T20I runs 4,096. The
  schema-only agent gets the schema in its prompt on Test and ODI, but looks it up with its SQL tool on T20I.
- **ODI:** some runs did not record their reasoning effort, output limit or token counts; `setting` says which.
- **IPL, shortened queries:** some saved queries are cut at 500 characters and could not be executed. Their `source` is
  `stored` or `unscorable`, and the file's `metric` field explains how they count. This affects 637 of the 922 GPT-5.4 Mini
  answers, so its IPL score is a minimum.
- **IPL, missing instances:** Qwen3-235B has 895 of the 922 instances.
- **IPL, prose before the query:** for answers marked `reextracted`, the SQL was taken from the first `SELECT` or `WITH`
  line. This applies to 135 Claude Sonnet 5.5 answers and 21 from Gemma 2 9B and Llama 3.1 8B.
- **Gemma 2 9B and Llama 3.1 8B** were limited to 512 output tokens per answer. This cut off 58 answers on ODI and T20I
  and 31 on IPL with domain knowledge. Their Test and schema-only IPL files do not record a limit.
- **GPT-6 Luna agent, T20I and IPL:** the prompt asked both for raw SQL only and for a `sql` code block, which may lower
  these scores.

## Other files

- **`agentic_gpt-6-luna/gpt-6-luna_agentic_ipl[_dk].jsonl`:** the agent's IPL answers, one record per line. The main README
  gives their DMA under the current rule; the `dma_correct` stored in the file needs exactly the gold's columns in the
  gold's order, so it is lower.
- **`<model>_bird.json`:** the same models on the BIRD dev set, for comparison. The records follow the BIRD fields
  (`question_id`, ...) with the generated SQL, scores or both. A `dma_correct` stored there also needs exactly the gold's
  columns, so do not compare it with the CricBench scores.
