# CricBench Test: final results

All numbers are on 132 base questions x 4 languages (English and code-mixed Hindi, Punjabi, Telugu) = **528 instances** per model and condition. EX = the query executes; DMA = the answer contains the gold result (same rows in any order, every gold column present, extra columns and a different column order accepted, floats rounded to 2 dp; `scripts/dma_eval.py`). SO = schema only; DK = schema + Test domain-knowledge prompt. Intervals are 95% bootstrap intervals that resample the base questions (10,000 resamples, seed 7); the DK − SO and agentic gains pair each question's two answers.

## Single-shot

| Model | EX SO | DMA SO | EX DK | DMA DK | DK − SO [95% CI] |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 99.6 | 51.9 | 99.4 | 69.1 | +17.2 [+11.4, +23.1] |
| GPT-6 Luna | 100.0 | 39.8 | 98.7 | 64.0 | +24.2 [+17.4, +31.2] |
| Claude Sonnet 5.5 | 98.1 | 63.6 | 98.1 | 70.8 | +7.2 [+3.0, +11.6] |
| Claude Haiku 4.5 | 93.9 | 16.9 | 91.7 | 44.5 | +27.7 [+20.8, +34.7] |
| GPT-5.4 Mini | 96.4 | 10.8 | 95.5 | 35.4 | +24.6 [+18.8, +30.9] |
| GPT-5.4 Mini, high reasoning | 99.8 | 36.4 | 99.8 | 61.6 | +25.2 [+18.4, +32.2] |
| DeepSeek V4-Pro | 97.9 | 38.8 | 97.7 | 60.6 | +21.8 [+15.2, +28.4] |
| DeepSeek V4.1-Flash | 97.0 | 22.2 | 96.4 | 51.1 | +29.0 [+22.5, +35.6] |
| Qwen3-235B | 85.2 | 12.7 | 82.2 | 16.7 | +4.0 [+0.2, +7.6] |
| Gemma 2 9B | 88.3 | 0.6 | 74.6 | 4.5 | +4.0 [+1.1, +7.4] |
| Llama 3.1 8B | 76.3 | 1.3 | 76.9 | 6.1 | +4.7 [+2.3, +7.4] |

## Agentic (GPT-6 Luna in text2sql-framework) vs single-shot

| Condition | Single-shot DMA | Agentic DMA | Gain [95% CI] | Agentic EX | LLM calls / q | SQL errors / q | Output tokens / q |
|---|---:|---:|---:|---:|---:|---:|---:|
| SO | 39.8 | 65.9 | +26.1 [+19.3, +33.0] | 100.0 | 5.6 | 0.05 | 1185 |
| DK | 64.0 | 72.9 | +8.9 [+4.5, +13.4] | 100.0 | 4.9 | 0.04 | 924 |

## DMA by language

| Model | Cond. | English | Hindi | Punjabi | Telugu |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | SO | 56.1 | 51.5 | 48.5 | 51.5 |
| GPT-6.2 Sol | DK | 72.7 | 68.9 | 66.7 | 68.2 |
| GPT-6 Luna | SO | 43.2 | 37.9 | 40.9 | 37.1 |
| GPT-6 Luna | DK | 64.4 | 64.4 | 62.1 | 65.2 |
| GPT-6 Luna agentic | SO | 69.7 | 65.2 | 63.6 | 65.2 |
| GPT-6 Luna agentic | DK | 74.2 | 71.2 | 75.8 | 70.5 |
| Claude Sonnet 5.5 | SO | 69.7 | 68.2 | 49.2 | 67.4 |
| Claude Sonnet 5.5 | DK | 75.0 | 73.5 | 62.1 | 72.7 |
| Claude Haiku 4.5 | SO | 22.7 | 15.2 | 13.6 | 15.9 |
| Claude Haiku 4.5 | DK | 49.2 | 48.5 | 40.2 | 40.2 |
| GPT-5.4 Mini | SO | 13.6 | 11.4 | 9.8 | 8.3 |
| GPT-5.4 Mini | DK | 40.9 | 33.3 | 31.8 | 35.6 |
| GPT-5.4 Mini, high reasoning | SO | 40.2 | 34.1 | 34.8 | 36.4 |
| GPT-5.4 Mini, high reasoning | DK | 65.2 | 56.8 | 60.6 | 63.6 |
| DeepSeek V4-Pro | SO | 37.9 | 39.4 | 40.9 | 37.1 |
| DeepSeek V4-Pro | DK | 64.4 | 54.5 | 63.6 | 59.8 |
| DeepSeek V4.1-Flash | SO | 24.2 | 18.2 | 26.5 | 19.7 |
| DeepSeek V4.1-Flash | DK | 53.8 | 52.3 | 48.5 | 50.0 |
| Qwen3-235B | SO | 20.5 | 17.4 | 3.8 | 9.1 |
| Qwen3-235B | DK | 17.4 | 17.4 | 14.4 | 17.4 |
| Gemma 2 9B | SO | 1.5 | 0.0 | 0.8 | 0.0 |
| Gemma 2 9B | DK | 5.3 | 6.1 | 2.3 | 4.5 |
| Llama 3.1 8B | SO | 3.0 | 0.8 | 0.8 | 0.8 |
| Llama 3.1 8B | DK | 9.8 | 6.8 | 3.8 | 3.8 |

## How each model was run

- **GPT-6.2 Sol** (`results/gpt-6.2-sol/final_test_gpt-6.2-sol.json`, `_dk.json`): provider-default reasoning effort; max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna** (`results/gpt-6-luna/final_test_gpt-6-luna.json`, `_dk.json`): provider-default reasoning effort (medium); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **GPT-6 Luna agentic** (`results/agentic_gpt-6-luna/final_test_gpt-6-luna_agentic.json`, `_dk.json`): text2sql-framework @ aaaea46, its native agent loop and execute_sql tool; same SO/DK prompt with the schema (final query asked in a sql code block); read-only database, 100-row cap and 60 s per tool query, 50-iteration cap; provider defaults; OpenRouter sync API, 8 in parallel; final SQL scored with the single-shot scorer (SQL time limit 60 s plus one 300 s retry).
- **Claude Sonnet 5.5** (`results/claude-sonnet-5.5/final_test_claude-sonnet-5.5.json`, `_dk.json`): provider-default adaptive thinking (effort high); max output tokens 16000; OpenRouter Batch API (2 answers through the sync endpoint with the same request); SQL time limit 60 s plus one 300 s retry.
- **Claude Haiku 4.5** (`results/claude-haiku-4.5/final_test_claude-haiku-4.5.json`, `_dk.json`): OpenRouter sync API; the benchmark's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **GPT-5.4 Mini** (`results/gpt-5.4-mini/final_test_gpt-5.4-mini.json`, `_dk.json`): OpenRouter sync API; the benchmark's prompts as system and user messages; provider-default reasoning and sampling; max output tokens 16000; SQL time limit 60 s plus one 300 s retry.
- **GPT-5.4 Mini, high reasoning** (`results/gpt-5.4-mini/final_test_gpt-5.4-mini_high.json`, `_high_dk.json`): reasoning effort high; otherwise as GPT-5.4 Mini. The 2 schema-only answers that reached the 16000-token limit were rerun with 64000 (OpenRouter Batch API).
- **DeepSeek V4-Pro** (`results/deepseek-v4-pro/final_test_deepseek-v4-pro.json`, `_dk.json`): OpenRouter sync API, snapshot 0813 served by DeepSeek; the benchmark's prompts as system and user messages; reasoning on (effort high); temperature 0 sent, which DeepSeek ignores when reasoning is on; max output tokens 64000; SQL time limit 60 s plus one 300 s retry; run 2026-12-27.
- **DeepSeek V4.1-Flash** (`results/deepseek-v4.1-flash-1214/final_test_deepseek-v4.1-flash-1214.json`, `_dk.json`): OpenRouter sync API, snapshot 1214 served by DeepSeek; the benchmark's prompts as system and user messages; reasoning off; temperature 0 sent; max output tokens 4096; SQL time limit 60 s plus one 300 s retry.
- **Qwen3-235B** (`results/qwen3-235b-a22b-2507/final_test_qwen3-235b-a22b-2507.json`, `_dk.json`): temperature 0 (top_p and top_k not sent); max output tokens 17000; OpenRouter sync API, DeepInfra only; the benchmark's prompts as system and user messages; SQL time limit 60 s plus one 300 s retry; run 2026-12-27.
- **Gemma 2 9B** (`results/gemma-2-9b-it/final_test_gemma-2-9b-it.json`, `_dk.json`): local vLLM 0.26.0 on SLURM, bf16, temperature 0, max output tokens 512; SQL time limit 20 s.
- **Llama 3.1 8B** (`results/llama-3.1-8b-instruct/final_test_llama-3.1-8b-instruct.json`, `_dk.json`): local vLLM 0.26.0 on SLURM, bf16, temperature 0, max output tokens 512, except the answers that reached 512 (8 SO, 4 DK): those were run again with 4096, and 5 SO and 3 DK still reach it; SQL time limit 20 s.

## Notes

- **SQL time limit.** Each predicted query gets 60 s plus one 300 s retry, except Gemma 2 9B and Llama 3.1 8B (20 s).
- **Truncated** in a file's summary counts answers that used the whole output budget; they are scored as given (an empty answer is wrong).
- **cost_usd** is the per-call cost OpenRouter reported (a list-price estimate where the provider billed through the user's own key).
