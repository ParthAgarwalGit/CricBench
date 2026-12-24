# CricBench Test: final results

All numbers are on the **corrected Test gold**: 134 base questions x 4 languages (English and code-mixed Hindi, Punjabi, Telugu) = **536 instances** per model and condition. The gold audit corrected 74 gold queries and excluded 35 of the 169 questions as unanswerable, tied or ambiguous. EX = the query executes; DMA = the answer contains the gold result (same rows in any order, every gold column present, extra columns and a different column order accepted, floats rounded to 2 dp; `scripts/dma_eval.py`). SO = schema only; DK = schema + Test domain-knowledge prompt. Intervals are 95% bootstrap intervals that resample the base questions (10,000 resamples, seed 7).

## Single-shot

| Model | EX SO | DMA SO | EX DK | DMA DK | DK − SO [95% CI] |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 98.9 | 52.2 | 98.9 | 69.4 | +17.2 [+11.4, +23.1] |
| GPT-6 Luna | 95.9 | 38.2 | 98.5 | 62.9 | +24.6 [+17.7, +31.7] |
| Claude Sonnet 5.5 | 96.6 | 62.1 | 98.1 | 70.1 | +8.0 [+3.9, +12.5] |
| Claude Haiku 4.5 | 93.5 | 17.4 | 91.2 | 44.2 | +26.9 [+20.0, +34.0] |
| GPT-5.4 Mini | 96.3 | 10.6 | 95.1 | 34.7 | +24.1 [+18.3, +30.0] |
| DeepSeek V4-Pro | 98.5 | 39.4 | 98.5 | 57.5 | +18.1 [+11.9, +24.6] |
| Qwen3-235B | 95.1 | 11.9 | 90.1 | 20.1 | +8.2 [+3.7, +12.7] |

## Agentic (GPT-6 Luna in text2sql-framework) vs single-shot

| Condition | Single-shot DMA | Agentic DMA | Gain [95% CI] | Agentic EX | LLM calls / q | SQL errors / q | Output tokens / q |
|---|---:|---:|---:|---:|---:|---:|---:|
| SO | 38.2 | 64.9 | +26.7 [+20.0, +33.6] | 100.0 | 5.6 | 0.04 | 1176 |
| DK | 62.9 | 71.8 | +9.0 [+4.9, +13.4] | 100.0 | 4.9 | 0.04 | 919 |

## DMA by language

| Model | Cond. | English | Hindi | Punjabi | Telugu |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | SO | 55.2 | 52.2 | 49.3 | 52.2 |
| GPT-6.2 Sol | DK | 73.1 | 69.4 | 67.2 | 67.9 |
| GPT-6 Luna | SO | 41.8 | 35.8 | 39.6 | 35.8 |
| GPT-6 Luna | DK | 62.7 | 63.4 | 61.2 | 64.2 |
| GPT-6 Luna agentic | SO | 68.7 | 64.2 | 62.7 | 64.2 |
| GPT-6 Luna agentic | DK | 73.1 | 70.1 | 74.6 | 69.4 |
| Claude Sonnet 5.5 | SO | 66.4 | 66.4 | 49.3 | 66.4 |
| Claude Sonnet 5.5 | DK | 73.9 | 72.4 | 61.9 | 72.4 |
| Claude Haiku 4.5 | SO | 23.1 | 15.7 | 14.2 | 16.4 |
| Claude Haiku 4.5 | DK | 49.3 | 47.8 | 40.3 | 39.6 |
| GPT-5.4 Mini | SO | 13.4 | 11.2 | 9.7 | 8.2 |
| GPT-5.4 Mini | DK | 40.3 | 32.8 | 31.3 | 34.3 |
| DeepSeek V4-Pro | SO | 40.3 | 41.0 | 38.8 | 37.3 |
| DeepSeek V4-Pro | DK | 56.7 | 58.2 | 58.2 | 56.7 |
| Qwen3-235B | SO | 20.1 | 10.4 | 8.2 | 9.0 |
| Qwen3-235B | DK | 26.1 | 20.1 | 11.9 | 22.4 |

## How each model was run

- **GPT-6.2 Sol** (`results/gpt-6.2-sol/final_test_gpt-6.2-sol.json`, `_dk.json`): provider-default reasoning effort; max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna** (`results/gpt-6-luna/final_test_gpt-6-luna.json`, `_dk.json`): provider-default reasoning effort (medium); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna agentic** (`results/agentic_gpt-6-luna/final_test_gpt-6-luna_agentic.json`, `_dk.json`): text2sql-framework @ aaaea46, its native agent loop and execute_sql tool; same SO/DK prompt with the schema (final query asked in a sql code block); read-only database, 100-row cap and 60 s per tool query, 50-iteration cap; provider defaults; OpenRouter sync API, 8 in parallel; final SQL scored with the single-shot scorer (SQL time limit 60 s plus one 300 s retry).
- **Claude Sonnet 5.5** (`results/claude-sonnet-5.5/final_test_claude-sonnet-5.5.json`, `_dk.json`): provider-default adaptive thinking (effort high); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **Claude Haiku 4.5** (`results/claude-haiku-4.5/final_test_claude-haiku-4.5.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **GPT-5.4 Mini** (`results/gpt-5.4-mini/final_test_gpt-5.4-mini.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **DeepSeek V4-Pro** (`results/deepseek-v4-pro/final_test_deepseek-v4-pro.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **Qwen3-235B** (`results/qwen3-235b-a22b-2507/final_test_qwen3-235b-a22b-2507.json`, `_dk.json`): generation settings not recorded in the repo; SQL time limit 60 s plus one 300 s retry.

## Notes

- **Gold.** The released Test gold has errors in 109 of 169 questions. The corrected gold fixes 74 queries and leaves out 35 questions; every record gives the gold SQL it was scored against and whether the audit changed it (`gold_audit`: `unchanged` or `corrected`). The corrected gold and the audit are in `data/test_gold_audit/`.
- **SQL time limit.** Each predicted query gets 60 s plus one 300 s retry.
- **Truncated** in a file's summary counts answers that used the whole output budget; they are scored as given (an empty answer is wrong).
- **cost_usd** is the per-call cost OpenRouter reported (a list-price estimate where the provider billed through the user's own key).
