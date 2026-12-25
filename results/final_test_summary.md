# CricBench Test: final results

All numbers are on the **corrected Test gold**: 132 base questions x 4 languages (English and code-mixed Hindi, Punjabi, Telugu) = **528 instances** per model and condition. The gold audit excluded 37 of the 169 questions: 35 as unanswerable, tied or ambiguous, and 2 (Q8, Q13) whose corrected query returns no rows, which DMA would score as correct for any empty answer. 72 of the 132 scored questions have a corrected gold query. EX = the query executes; DMA = the answer contains the gold result (same rows in any order, every gold column present, extra columns and a different column order accepted, floats rounded to 2 dp; `scripts/dma_eval.py`). SO = schema only; DK = schema + Test domain-knowledge prompt. Intervals are 95% bootstrap intervals that resample the base questions (10,000 resamples, seed 7); the DK − SO and agentic gains pair each question's two answers.

## Single-shot

| Model | EX SO | DMA SO | EX DK | DMA DK | DK − SO [95% CI] |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 99.1 | 51.5 | 98.9 | 68.9 | +17.4 [+11.7, +23.3] |
| GPT-6 Luna | 100.0 | 39.8 | 98.7 | 64.0 | +24.2 [+17.4, +31.2] |
| Claude Sonnet 5.5 | 97.9 | 63.4 | 98.1 | 70.8 | +7.4 [+3.2, +11.7] |
| Claude Haiku 4.5 | 93.4 | 16.9 | 91.3 | 44.5 | +27.7 [+20.8, +34.7] |
| GPT-5.4 Mini | 96.4 | 10.8 | 95.1 | 35.2 | +24.4 [+18.6, +30.5] |
| DeepSeek V4-Pro | 98.7 | 38.8 | 98.5 | 58.3 | +19.5 [+13.4, +25.8] |
| Qwen3-235B | 95.1 | 11.7 | 90.0 | 20.3 | +8.5 [+4.0, +13.3] |
| Gemma 2 9B | 83.7 | 2.5 | 78.8 | 4.4 | +1.9 [-2.1, +5.9] |
| Llama 3.1 8B | 79.0 | 1.5 | 78.6 | 5.3 | +3.8 [+1.3, +6.6] |

## Agentic (GPT-6 Luna in text2sql-framework) vs single-shot

| Condition | Single-shot DMA | Agentic DMA | Gain [95% CI] | Agentic EX | LLM calls / q | SQL errors / q | Output tokens / q |
|---|---:|---:|---:|---:|---:|---:|---:|
| SO | 39.8 | 65.9 | +26.1 [+19.3, +33.0] | 100.0 | 5.6 | 0.05 | 1185 |
| DK | 64.0 | 72.9 | +8.9 [+4.5, +13.4] | 100.0 | 4.9 | 0.04 | 924 |

## DMA by language

| Model | Cond. | English | Hindi | Punjabi | Telugu |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | SO | 54.5 | 51.5 | 48.5 | 51.5 |
| GPT-6.2 Sol | DK | 72.7 | 68.9 | 66.7 | 67.4 |
| GPT-6 Luna | SO | 43.2 | 37.9 | 40.9 | 37.1 |
| GPT-6 Luna | DK | 64.4 | 64.4 | 62.1 | 65.2 |
| GPT-6 Luna agentic | SO | 69.7 | 65.2 | 63.6 | 65.2 |
| GPT-6 Luna agentic | DK | 74.2 | 71.2 | 75.8 | 70.5 |
| Claude Sonnet 5.5 | SO | 69.7 | 67.4 | 49.2 | 67.4 |
| Claude Sonnet 5.5 | DK | 75.0 | 73.5 | 62.1 | 72.7 |
| Claude Haiku 4.5 | SO | 22.7 | 15.2 | 13.6 | 15.9 |
| Claude Haiku 4.5 | DK | 49.2 | 48.5 | 40.2 | 40.2 |
| GPT-5.4 Mini | SO | 13.6 | 11.4 | 9.8 | 8.3 |
| GPT-5.4 Mini | DK | 40.9 | 33.3 | 31.8 | 34.8 |
| DeepSeek V4-Pro | SO | 39.4 | 40.9 | 38.6 | 36.4 |
| DeepSeek V4-Pro | DK | 57.6 | 59.1 | 59.1 | 57.6 |
| Qwen3-235B | SO | 20.5 | 10.6 | 7.6 | 8.3 |
| Qwen3-235B | DK | 26.5 | 20.5 | 12.1 | 22.0 |
| Gemma 2 9B | SO | 2.3 | 2.3 | 1.5 | 3.8 |
| Gemma 2 9B | DK | 5.3 | 3.8 | 3.0 | 5.3 |
| Llama 3.1 8B | SO | 2.3 | 2.3 | 0.8 | 0.8 |
| Llama 3.1 8B | DK | 9.1 | 5.3 | 2.3 | 4.5 |

## How each model was run

- **GPT-6.2 Sol** (`results/gpt-6.2-sol/final_test_gpt-6.2-sol.json`, `_dk.json`): provider-default reasoning effort; max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna** (`results/gpt-6-luna/final_test_gpt-6-luna.json`, `_dk.json`): provider-default reasoning effort (medium); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna agentic** (`results/agentic_gpt-6-luna/final_test_gpt-6-luna_agentic.json`, `_dk.json`): text2sql-framework @ aaaea46, its native agent loop and execute_sql tool; same SO/DK prompt with the schema (final query asked in a sql code block); read-only database, 100-row cap and 60 s per tool query, 50-iteration cap; provider defaults; OpenRouter sync API, 8 in parallel; final SQL scored with the single-shot scorer (SQL time limit 60 s plus one 300 s retry).
- **Claude Sonnet 5.5** (`results/claude-sonnet-5.5/final_test_claude-sonnet-5.5.json`, `_dk.json`): provider-default adaptive thinking (effort high); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **Claude Haiku 4.5** (`results/claude-haiku-4.5/final_test_claude-haiku-4.5.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **GPT-5.4 Mini** (`results/gpt-5.4-mini/final_test_gpt-5.4-mini.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **DeepSeek V4-Pro** (`results/deepseek-v4-pro/final_test_deepseek-v4-pro.json`, `_dk.json`): OpenRouter sync API; the paper's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **Qwen3-235B** (`results/qwen3-235b-a22b-2507/final_test_qwen3-235b-a22b-2507.json`, `_dk.json`): generation settings not recorded in the repo; SQL time limit 60 s plus one 300 s retry.
- **Gemma 2 9B** (`results/gemma-2-9b-it/final_test_gemma-2-9b-it.json`, `_dk.json`): the answers of the earlier published run (`results/test_old_version/gemma-2-9b-it/gemma-2-9b-it_test.json`, `_test_dk.json`), executed again and scored against the corrected gold; SQL time limit 20 s, not the 60 s plus retry of the runs above.
- **Llama 3.1 8B** (`results/llama-3.1-8b-instruct/final_test_llama-3.1-8b-instruct.json`, `_dk.json`): the answers of the earlier published run (`results/test_old_version/llama-3.1-8b-instruct/llama-3.1-8b-instruct_test.json.zip`, `_test_dk.json`), executed again and scored against the corrected gold; SQL time limit 20 s, not the 60 s plus retry of the runs above.

## Notes

- **Gold.** The released Test gold has errors in 109 of 169 questions. The corrected gold fixes 74 queries and leaves out 37 questions (Q8 and Q13 among the corrected ones, because their corrected query returns no rows); every record gives the gold SQL it was scored against and whether the audit changed it (`gold_audit`: `unchanged` or `corrected`). The corrected gold and the audit are in `data/test_gold_audit/`.
- **SQL time limit.** Each predicted query gets 60 s plus one 300 s retry, except Gemma 2 9B and Llama 3.1 8B (20 s).
- **Truncated** in a file's summary counts answers that used the whole output budget; they are scored as given (an empty answer is wrong).
- **cost_usd** is the per-call cost OpenRouter reported (a list-price estimate where the provider billed through the user's own key).
