# results_bird/

The BIRD dev-set runs, one folder per model, kept apart from the CricBench format runs in [`results/`](../results/README.md).

`<model>/<model>_bird.json` holds the same models' runs on the BIRD dev set, for comparison. The records follow the BIRD fields
(`question_id`, ...) with the generated SQL, scores or both. BIRD scores need exactly the gold's columns in the gold's order,
so do not compare them with the CricBench scores.

`gpt-5.4-mini/gpt-5.4-mini_bird.json` is the 400-question run of plain GPT-5.4 Mini. The file does not record its reasoning
setting, and it is not the high-reasoning Mini run (that is `gpt-5.4-mini/final_bird_gpt-5.4-mini_high.json` below).

## BIRD with evidence, zero-shot (`final_bird_<model>.json`)

`<model>/final_bird_<model>.json` (`gpt-5.4-mini/final_bird_gpt-5.4-mini_high.json` for Mini, run at high reasoning) holds the Section 5.6 runs: GPT-6.2 Sol, GPT-5.4 Mini, DeepSeek V4 Pro and
DeepSeek V4.1 Flash on 767 BIRD dev questions (50% of dev_20240627), with each question's BIRD `evidence` hint
added to the prompt as "External knowledge: ...". Zero-shot, schema read from the database.

- Question set: [`bird_half767_ids.json`](bird_half767_ids.json). It is the 400-question subset used by the
  `<model>_bird.json` files plus 367 more drawn with seed 42, so the difficulty mix matches dev
  (463 simple, 232 moderate, 72 challenging); all 11 databases are covered.
- Scoring: these files use the same tolerant DMA as the CricBench results (every gold column present,
  extra or reordered columns allowed, same rows, floats to 2 dp), so they can be compared with `results/`.
  The note above about exact column order applies to the `<model>_bird.json` files only.
- Settings (in each file's `setting` field): Sol at medium reasoning effort and Mini at high, through the
  OpenRouter Batch API; DeepSeek at temperature 0 with reasoning on, 16,000 max output tokens, served by DeepSeek.

| Model | N | EX % | DMA % | Simple | Moderate | Challenging |
|---|---|---|---|---|---|---|
| DeepSeek V4 Pro | 767 | 99.7 | 60.2 | 66.3 | 52.2 | 47.2 |
| GPT-6.2 Sol | 767 | 99.5 | 60.0 | 65.9 | 54.3 | 40.3 |
| DeepSeek V4.1 Flash | 767 | 99.6 | 59.3 | 65.9 | 51.3 | 43.1 |
| GPT-5.4 Mini (high) | 767 | 99.5 | 55.8 | 60.9 | 50.0 | 41.7 |
