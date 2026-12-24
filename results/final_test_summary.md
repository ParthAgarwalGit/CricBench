# CricBench Test: final results

All numbers are on the **corrected Test gold**: 134 base questions x 4 languages (English and code-mixed Hindi, Punjabi, Telugu) = **536 instances** per model and condition. The gold audit corrected 74 gold queries and excluded 35 of the 169 questions as unanswerable, tied or ambiguous. EX = the query executes; DMA = order-insensitive exact match of the result rows (floats rounded to 2 dp). SO = schema only; DK = schema + Test domain-knowledge prompt. Intervals are 95% bootstrap intervals that resample the base questions (10,000 resamples, seed 7).

## Single-shot

| Model | EX SO | DMA SO | EX DK | DMA DK | DK − SO [95% CI] | Answers |
|---|---:|---:|---:|---:|---:|---|
| GPT-6.2 Sol | 98.9 | 45.0 | 98.9 | 59.5 | +14.6 [+9.3, +20.0] | new run |
| GPT-6 Luna | 95.9 | 31.2 | 98.5 | 55.0 | +23.9 [+17.4, +30.4] | new run |
| Claude Sonnet 5.5 | 96.6 | 36.8 | 98.1 | 53.9 | +17.2 [+11.6, +23.1] | new run |
| Claude Haiku 4.5 | 93.5 | 8.2 | 91.2 | 35.8 | +27.6 [+20.9, +34.3] | rerun |
| GPT-5.4 Mini | 96.3 | 8.8 | 95.2 | 32.1 | +23.3 [+17.5, +29.3] | rerun |
| DeepSeek V4-Pro | 98.5 | 34.3 | 98.5 | 52.4 | +18.1 [+11.9, +24.4] | rerun |
| Qwen3-235B | 95.0 | 11.6 | 90.1 | 19.2 | +7.6 [+3.5, +12.1] | published run |

## Agentic (GPT-6 Luna in text2sql-framework) vs single-shot

| Condition | Single-shot DMA | Agentic DMA | Gain [95% CI] | Agentic EX | LLM calls / q | SQL errors / q | Output tokens / q |
|---|---:|---:|---:|---:|---:|---:|---:|
| SO | 31.2 | 49.8 | +18.7 [+12.1, +25.2] | 100.0 | 5.6 | 0.04 | 1176 |
| DK | 55.0 | 60.6 | +5.6 [+1.3, +9.9] | 100.0 | 4.9 | 0.04 | 919 |

## DMA by language

| Model | Cond. | English | Hindi | Punjabi | Telugu |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | SO | 48.5 | 43.3 | 39.5 | 48.5 |
| GPT-6.2 Sol | DK | 60.5 | 59.7 | 56.7 | 61.2 |
| GPT-6 Luna | SO | 32.1 | 28.4 | 30.6 | 33.6 |
| GPT-6 Luna | DK | 54.5 | 56.0 | 53.0 | 56.7 |
| GPT-6 Luna agentic | SO | 53.7 | 46.3 | 49.2 | 50.0 |
| GPT-6 Luna agentic | DK | 61.2 | 60.5 | 62.7 | 58.2 |
| Claude Sonnet 5.5 | SO | 39.5 | 39.5 | 29.1 | 38.8 |
| Claude Sonnet 5.5 | DK | 61.2 | 57.5 | 44.0 | 53.0 |
| Claude Haiku 4.5 | SO | 10.4 | 8.2 | 6.0 | 8.2 |
| Claude Haiku 4.5 | DK | 38.8 | 38.1 | 31.3 | 35.1 |
| GPT-5.4 Mini | SO | 9.7 | 10.4 | 7.5 | 7.5 |
| GPT-5.4 Mini | DK | 36.6 | 31.3 | 29.1 | 31.3 |
| DeepSeek V4-Pro | SO | 35.1 | 35.1 | 32.8 | 34.3 |
| DeepSeek V4-Pro | DK | 50.8 | 56.0 | 53.7 | 49.2 |
| Qwen3-235B | SO | 19.4 | 10.4 | 7.5 | 9.0 |
| Qwen3-235B | DK | 24.6 | 20.1 | 10.4 | 21.6 |

## How each model was run

- **GPT-6.2 Sol** (`results/gpt6.2sol/final_test_gpt-6.2-sol.json`, `_DK.json`): provider-default reasoning effort; max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna** (`results/gpt6luna/final_test_gpt-6-luna.json`, `_DK.json`): provider-default reasoning effort (medium); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna agentic** (`results/agentic_gpt-6-luna/final_test_gpt-6-luna_agentic.json`, `_DK.json`): text2sql-framework @ aaaea46, its native agent loop and execute_sql tool; same SO/DK prompt with the schema (final query asked in a sql code block); read-only database, 100-row cap and 60 s per tool query, 50-iteration cap; provider defaults; OpenRouter sync API, 8 in parallel; final SQL scored with the single-shot scorer (SQL time limit 60 s plus one 300 s retry).
- **Claude Sonnet 5.5** (`results/claudesonnet5.5/final_test_claude-sonnet-5.5.json`, `_DK.json`): provider-default adaptive thinking (effort high); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **Claude Haiku 4.5** (`results/haiku4.5/final_test_claude-haiku-4.5.json`, `_DK.json`): rerun on 21-22 Dec 2026 through the OpenRouter sync API with the paper's prompts (system + user messages), provider-default reasoning and sampling, max output tokens 16000; SQL time limit 60 s plus one 300 s retry. This is not the call path of the published run (published run: Claude Code CLI `claude -p` with tools disabled), so scores differ from the published answers..
- **GPT-5.4 Mini** (`results/gpt5.4mini/final_test_gpt-5.4-mini.json`, `_DK.json`): rerun on 21-22 Dec 2026 through the OpenRouter sync API with the paper's prompts (system + user messages), provider-default reasoning and sampling, max output tokens 16000; SQL time limit 60 s plus one 300 s retry. This is not the call path of the published run (published run: Codex CLI `codex exec`, reasoning effort low), so scores differ from the published answers..
- **DeepSeek V4-Pro** (`results/deepseekV4Pro/final_test_deepseek-v4-pro.json`, `_DK.json`): rerun on 21-22 Dec 2026 through the OpenRouter sync API with the paper's prompts (system + user messages), provider-default reasoning and sampling, max output tokens 16000; SQL time limit 60 s plus one 300 s retry. This is not the call path of the published run (published run: call settings not recorded in the repo), so scores differ from the published answers..
- **Qwen3-235B** (`results/qwen3-235b/final_test_qwen3-235b-a22b-2507.json`, `_DK.json`): original answers of the published run (complete SQL), re-executed and scored against the corrected gold; SQL time limit 60 s plus one 300 s retry. Not rerun: the OpenRouter workspace used for the reruns has no provider key for Qwen..

## Notes

- **Gold.** The released Test gold has errors in 109 of 169 questions. The corrected gold fixes 74 queries and leaves out 35 questions; every record gives the gold SQL it was scored against and whether the audit changed it (`gold_audit`: `unchanged` or `corrected`). The corrected gold and the audit are in `data/test_gold_audit/`.
- **Reruns.** The stored Test SQL of Claude Haiku 4.5, GPT-5.4 Mini and DeepSeek V4-Pro is cut off at 500 characters, so their published answers could not be re-executed against the corrected gold. All 536 instances were answered again in both conditions with one setup per model. These reruns are not the published runs: on the same instances, their DMA differs from the published answers by 4 to 27 points, in both directions, because the published runs used other call paths (listed above).
- **Qwen3-235B** keeps its original answers (complete SQL), rescored against the corrected gold.
- **SQL time limit.** Each predicted query gets 60 s plus one 300 s retry. Scoring ran up to 8 queries in parallel, so a few slow queries hit the limit only because of load. Answers that timed out in this scoring were executed again with 4 in parallel, and count as executed if they then finished in time (their `dma` is scored as usual). Qwen3-235B's answers to unchanged questions keep their published scores.
- **Truncated** in a file's summary counts answers that used the whole output budget; they are scored as given (an empty answer is wrong).
- **cost_usd** is the per-call cost OpenRouter reported (a list-price estimate where the provider billed through the user's own key).
