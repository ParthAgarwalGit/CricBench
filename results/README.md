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
| `_high` | Run at reasoning effort high (GPT-5.4 Mini on every format) |
| `_dk` | Schema + domain-knowledge prompt; without it, schema only |

Each file has the run settings, a `summary` (EX and DMA overall and per language) and one entry per instance in
`records`, with the question, the gold SQL, the model's SQL and both scores. DMA follows
[`scripts/dma_eval.py`](../scripts/dma_eval.py): the answer has to contain the gold result, and extra columns or a different
column order are accepted.

To check the scores, [`tools/rescore_results.py`](../tools/rescore_results.py) reruns the saved SQL against the pinned
databases, and [`tools/update_tables.py`](../tools/update_tables.py) compares the published tables with these files.

- **Answers close to the time limit** can pass or fail depending on the machine. An answer counts as executed when it
  finished under the limit in five runs on its own on SQLite 3.55.0; `tools/rescore_results.py` keeps a saved verdict
  that only times out on a slower machine.
- **Settings differ between formats**, so compare models within a format. The `setting` field lists what was recorded for
  each run.
- **IPL files** have two more fields per record. `source` says whether the score comes from running the SQL (`executed`)
  or, for SQL that was saved in shortened form, from the score set at run time (`stored`) or counts as wrong
  (`unscorable`). `reextracted` is explained in the next point.
- **Answers that begin with prose**, in every file (any model, format and condition, the agent included): everything
  before the first line that begins with `SELECT` or `WITH` is dropped and the rest is run, and `reextracted` marks each
  answer this changed. An answer with no such line (a reply in words, or SQL glued to the end of a sentence) is run as
  returned and fails. Marked answers: Claude Sonnet 5.5 IPL SO 136 (its IPL score is 43.3 with this step and 37.3
  without it), Claude Sonnet 5.5 Test DK 1 and DeepSeek V4-Pro IPL DK 1. Fifteen answers begin with prose and have no
  such line: 11 from the GPT-6 Luna agent (T20I SO 9, ODI SO 1, IPL SO 1), where it answered in words, 1 from Claude
  Sonnet 5.5 IPL SO and 3 from DeepSeek V4-Pro (IPL DK 2, T20I SO 1). Answers that begin with an SQL comment count as SQL.
- **Gemma 2 9B and Llama 3.1 8B** ran with a limit of 512 output tokens on every format. The answers that reached it
  were rerun with 4096; each file's `setting` (`condition_meaning` in IPL) says how many. On Test, ODI and T20I,
  `truncated` marks the 23 that still reach 4096. The IPL files have no token counts; the IPL SO files say how many
  still reach it (8, all Llama), and for IPL DK it is not recorded. All of them are scored like any other answer.
- **GPT-5.4 Mini on IPL** has 637 answers that are `stored` or `unscorable`, so its score is a minimum. Its `_high` IPL files have
  no `source` or `reextracted` field, because every answer was saved in full and run as returned.
- **GPT-5.4 Mini** used reasoning tokens on T20I (reasoning effort low). It used none on Test, and its short ODI answers
  (about 200 output tokens) suggest none there either, so its T20I score is not comparable with the other two.
- **DeepSeek V4-Pro** (snapshot 0813) and **DeepSeek V4.1-Flash** (snapshot 1214) ran with these settings, the same for SO and DK:

  | Model | Format | Reasoning | Temperature | Max output tokens |
  |---|---|---|---|---:|
  | V4-Pro | Test | on, effort high | 0 (sent) | 64,000 |
  | V4-Pro | ODI, T20I, IPL | on, effort high | not sent (default 1.0) | 64,000 |
  | V4.1-Flash | Test, ODI, T20I, IPL | off | 0 (sent) | 4,096 |

  `top_p` was never sent (default 1.0). V4-Pro's temperature makes no difference, because DeepSeek
  [ignores it](https://api-docs.deepseek.com/guides/thinking_mode) when reasoning is on. Two V4.1-Flash answers reached the
  4,096 limit (IPL DK question 126, Telugu variant 1, and ODI SO question 87, English) and were rerun with 16,000; no answer of
  either model is cut off now. The IPL files of both have no `source` field, because every answer was saved in full; one V4-Pro
  IPL DK answer is marked `reextracted`.
- **Qwen3-235B on IPL** has 895 of the 922 instances, and its scores are over those 895. The 27 missing ones are the third
  Hindi and Telugu variants (25 Hindi, 2 Telugu), which were never sent to the model; they need a rerun.

## BIRD

The BIRD runs are kept apart from the CricBench formats, in [`results_bird/`](../results_bird/README.md).
