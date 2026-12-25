# CricBench

**A Multilingual Benchmark for Evaluating LLMs in Cricket Analytics**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](#license)

CricBench is the first Text-to-SQL benchmark designed specifically for **cricket analytics**. It evaluates the *intrinsic* SQL-generation ability of large language
models on specialized cricket data across four formats and four languages, under two prompting conditions: strict **schema-only** prompting (only the database
schema, no formulas or few-shot examples) and **schema+domain-knowledge (DK)** prompting (the same schema plus a compact block of cricket-specific facts).

- **573** expert-authored base questions → **2,414** evaluation instances
- **4 formats:** Test, ODI, T20I (international) and IPL (franchise)
- **4 languages:** English, and code-mixed **Hindi, Punjabi, Telugu** in their
  native Devanagari, Gurmukhi, and Telugu scripts
- Every gold query is hand-authored, cross-checked against [ESPNcricinfo](https://www.espncricinfo.com) / [Cricbuzz](https://www.cricbuzz.com), and signed off by a competitive-cricket domain expert

> **Key finding.** Frontier models almost always write SQL that runs (at least 94% of queries in every run), but even the best run returns the right data for
> only 72.9% of instances (GPT-6 Luna, agentic with domain knowledge on Test). No single model is best on every format. A compact domain-knowledge prompt raised accuracy in
> 29 of the 30 model-format pairs with final results for both (the exception is the GPT-6 Luna agent on ODI), but a large domain-reasoning gap remains.

---

## Repository structure

```
CricBench/
├── data/                        # Gold datasets (NL questions + gold SQL), one file per format
│   ├── full_datasets/
│   │   ├── test.json            #  169 base questions, corrected gold (37 excluded, 132 scored)
│   │   ├── odi.json             #  100 base questions (Q11, a duplicate of Q6, is excluded)
│   │   ├── t20i.json            #  104 base questions
│   │   └── ipl.json             #  200 base questions (+ extra code-mixed HI/TE variants)
│   └── test_gold_audit/         #  audit of the Test gold SQL, and the old (pre-audit) Test gold
├── schemas/                     # SQLite DDL, one file per database
│   ├── schema_ipl.sql
│   ├── schema_odi.sql
│   ├── schema_t20i.sql
│   └── schema_test.sql
├── evaluation_prompts/          # Schema+domain-knowledge (DK) system prompts, one per format
├── scripts/                     # Model clients, evaluation harness, and utilities
│   ├── config.yaml              #  dataset/DB/prompt paths, generation settings, timeouts, bootstrap settings
│   ├── run_eval.py              #  main harness: loads instances, calls the model, scores, checkpoints
│   ├── summarize_condition.py   #  EX / DMA with 95% CIs, overall and per language, for one run
│   ├── agentic_eval.py          #  agentic run (text2sql-framework tool loop), compared with a run_eval run
│   ├── check_gold.py            #  runs every gold query and reports failures, slow queries and answer mismatches
│   ├── run_dk_local.sh          #  drives a full DK evaluation (all 4 formats) against a local model server
│   ├── prompt_builder.py        #  builds schema-only / schema+DK system prompts (schema extracted live from the DB)
│   ├── cric_loader.py           #  loads CricBench gold queries, expands to language variants
│   ├── bird_loader.py           #  loads the BIRD dev set for the same-model BIRD comparison
│   ├── sql_extractor.py         #  cleans raw model output down to executable SQL
│   ├── db_exec.py               #  executes SQL read-only against the SQLite DB with a timeout
│   ├── dma_eval.py              #  DMA: checks that a result set contains the gold result
│   ├── scorer.py                #  scoring wrapper around dma_eval.py
│   ├── bootstrap_ci.py          #  cluster-bootstrap 95% confidence intervals
│   ├── classify_sql_features.py #  recomputes the gold-SQL feature statistics (paper Table 2)
│   ├── count_genuine.py         #  counts answered instances in a checkpoint file, or the instances a full run has
│   ├── report.py                #  builds result summaries/reports
│   ├── claude_client.py         #  Claude via the Claude Code CLI (`claude -p`)
│   ├── codex_client.py          #  OpenAI Responses API (OpenAI, or OpenRouter for any model it serves)
│   └── local_client.py          #  OpenAI-compatible chat-completions servers (Ollama, vLLM, ...)
├── tests/                       # Unit tests: python -m unittest discover tests
├── results/                     # Final results per model and format, and raw run outputs; see results/README.md
├── CITATION.cff
└── LICENSE
```

## Dataset

| Format | Base Q | Instances |
|:------:|:------:|:---------:|
| Test   | 169    | 676       |
| ODI    | 100    | 400       |
| T20I   | 104    | 416       |
| IPL    | 200    | 922       |
| **Total** | **573** | **2,414** |

Accounting: 573 base × 4 languages = 2,292 variants, **+122** additional IPL
code-mixed Hindi/Telugu variants = 2,414.

`data/full_datasets/test.json` is the corrected Test gold: it has corrected gold SQL where the audit in
[`data/test_gold_audit/`](data/test_gold_audit/gold_audit_test.md) found an error, and marks 37 questions
`"excluded": true`: 35 as unanswerable, tied or ambiguous, and Q8 and Q13 because their corrected query returns
no rows, which DMA would score as correct for any empty answer. The harness skips the excluded questions, so the
Test results use 132 of the 169 questions (528 instances), with the same `base_question_id`s as the published results.
The old, pre-audit Test gold is kept as
[`data/test_gold_audit/test_old_version.json`](data/test_gold_audit/test_old_version.json).
ODI question 11 repeats question 6 (same question and gold SQL), so it is marked `"excluded": true` in
`odi.json` and ODI is scored on 99 questions (396 instances).

### JSON format

Each record in a `data/full_datasets/*.json` file contains:

| Field | Description |
|-------|-------------|
| `db_id` | Target database (`tests`, `wc_db` for ODI, `t20i.db`, `ipl_db`) |
| `question` | Canonical (English) question |
| `question_english`, `question_hindi`, `question_punjabi`, `question_telugu` | Language variants (native script, code-mixed) |
| `query` | Gold SQL |
| `answer` | Gold result rows |
| `column_names` | Output column labels |
| `difficulty` | Legacy label (Easy/Medium/Hard); not used in evaluation, retained for reference |

> In IPL, the Hindi and Telugu variants are numbered (`question_hindi_1` … `question_hindi_3`,
> `question_telugu_1` … `question_telugu_3`); every question has `_1`, and some have up to
> two more, reflecting alternative code-mixing patterns. These are the 122 additional
> variants. In Test the single Hindi field is named `question_hindi_1`.

## Results

Data Match Accuracy (DMA, %) on the full sets, from the `final_*` files in [`results/`](results/README.md). SO = schema only,
DK = schema + domain knowledge, – = no final run.

| Model | Test SO | Test DK | ODI SO | ODI DK | T20I SO | T20I DK | IPL SO | IPL DK |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 51.5 | 68.9 | 24.2 | 35.9 | 59.4 | 68.5 | 44.0 | – |
| GPT-6 Luna | 39.8 | 64.0 | 20.5 | 30.1 | 55.8 | 69.0 | 27.8 | – |
| GPT-6 Luna, agentic | 65.9 | 72.9 | 37.1 | 35.4 | 64.4 | 68.8 | – | – |
| Claude Sonnet 5.5 | 63.4 | 70.8 | 33.3 | 36.9 | 67.8 | 71.6 | 43.2 | – |
| DeepSeek V4-Pro | 38.8 | 58.3 | – | – | – | – | – | – |
| Claude Haiku 4.5 | 16.9 | 44.5 | 7.1 | 20.7 | 7.2 | 23.8 | 7.9 | – |
| GPT-5.4 Mini | 10.8 | 35.2 | 3.0 | 18.4 | 33.9 | 48.3 | ≥13.2 | – |
| Qwen3-235B | 11.7 | 20.3 | 4.3 | 7.3 | 9.9 | 13.5 | 6.1 | – |
| Gemma 2 9B | 2.5 | 4.4 | 0.3 | 3.8 | 0.2 | 1.4 | 0.3 | 2.1 |
| Llama 3.1 8B | 1.5 | 5.3 | 0.0 | 1.8 | 0.0 | 1.9 | 0.5 | 1.8 |

- Test is scored on the corrected gold (528 instances) and ODI on 99 questions (396 instances); see Dataset.
  Confidence intervals and execution accuracy are in [`results/final_test_summary.md`](results/final_test_summary.md).
- The Gemma 2 9B and Llama 3.1 8B Test scores rescore their earlier answers with a 20 s SQL time limit; the other
  Test runs allow 60 s plus one retry.
- GPT-5.4 Mini's IPL score is a minimum, because many of its saved queries are cut off and cannot be executed.
- The GPT-6 Luna agent also has raw IPL runs. Scored with the same rule on the current gold, they reach 38.5 (SO) and
  36.6 (DK), so there the domain-knowledge prompt did not help.
- Run settings differ between formats, so compare models within a column rather than across formats; see
  [`results/README.md`](results/README.md).

## Databases

The SQLite databases are built from publicly available ball-by-ball data from
[Cricsheet](https://cricsheet.org), using the DDL in [`schemas/`](schemas). They are hosted on
Hugging Face at [`navya-1927/cricbench_databases`](https://huggingface.co/datasets/navya-1927/cricbench_databases)
(`ipl.db`, `odi.db`, `t20_I.db`, `tests.db`). The harness downloads a database on first
use when its path in `scripts/config.yaml` is an `hf://` path, and reuses the cached copy afterwards.
All four are pinned to the July 2026 files that the published scores use. If you download them yourself, take them from
[that revision](https://huggingface.co/datasets/navya-1927/cricbench_databases/tree/f4162eca480e4f6ebec5c81ada8f8d2301e32fa4):
the current `t20_I.db` has two extra columns in `Matches` (`series_name` and `gender`) that the benchmark does not use.

## Running the evaluation

```bash
pip install pyyaml numpy huggingface_hub
cd scripts                       # all commands and config paths are relative to scripts/
```

### SQLite version

Scoring needs **SQLite 3.53.0 or newer**, and the scripts stop on an older one. The published scores were checked on
SQLite 3.55.0. On older versions the same answer can fail:

- **Before 3.51.0**, many queries with an `EXISTS` subquery on `Deliveries` run into the time limit. Newer versions turn
  the subquery into a join and finish most of them in seconds.
- **3.51.0 and 3.51.1** can return [wrong results](https://www.sqlite.org/changes.html) for nested `EXISTS` queries.
- **Before 3.53.0**, a few saved queries are rejected with "no such column". Later versions run them.

Python uses the SQLite it was built with, which can be older than the one on your system. Check it, and use a conda-forge
Python if it is too old:

```bash
python -c "import sqlite3; print(sqlite3.sqlite_version)"
conda create -n cricbench -c conda-forge python=3.12 "libsqlite>=3.53"
```

Pick a client with `--client` and set its credentials:

| `--client` | Calls | Credentials |
|------------|-------|-------------|
| `codex`  | OpenAI Responses API | `OPENAI_API_KEY`; for OpenRouter also `OPENAI_BASE_URL=https://openrouter.ai/api/v1` and OpenRouter model ids (e.g. `openai/gpt-6-luna`, `anthropic/claude-sonnet-5.5`) |
| `local`  | OpenAI-compatible chat completions | `LOCAL_MODEL_BASE_URL` (default `http://localhost:11434/v1`), `LOCAL_MODEL_API_KEY` if the server needs one |
| `claude` | Claude Code CLI (`claude -p`) | a signed-in Claude Code installation |

```bash
# schema-only, full IPL set
python run_eval.py --benchmark ipl --client codex --model-slug openai/gpt-6-luna

# schema+domain knowledge
python run_eval.py --benchmark ipl --client codex --model-slug openai/gpt-6-luna --dk

# EX / DMA with 95% CIs for that run
python summarize_condition.py --model openai/gpt-6-luna --benchmark ipl --dk
```

- `--benchmark`: `ipl`, `odi`, `t20i`, `test` or `bird` (`cricbench` is accepted as the older name for `ipl`).
- `--dk` uses the DK prompt from `evaluation_prompts/`.
- `--resume` continues an interrupted run. Without it a run starts over, and an existing checkpoint is kept under a
  `.bak.jsonl` name.
- `--limit N` stops after N new instances; `--dry-run` stubs the model and writes to `scripts/outputs/dry_run/`.
- Each run writes `scripts/outputs/raw/<model>_<format>[_dk].jsonl` (one line per
  instance, written as it goes) and `scripts/outputs/records/…json` (at the end). `scripts/outputs/`
  is not tracked; copy finished records into `results/<model>/`. File names are listed in [`results/README.md`](results/README.md).
- `config.yaml` sets the generation settings: `codex` (`max_output_tokens`, which includes
  reasoning tokens, and `reasoning_effort`) and `local` (`max_tokens`, `temperature`). Responses that
  hit the output cap are recorded with `"truncated": true` and reported by `summarize_condition.py`.

To compare an agentic pipeline with a finished `run_eval.py` run on the same instances:

```bash
pip install "text2sql-framework[openai] @ git+https://github.com/Text2SqlAgent/text2sql-framework" pandas tabulate
python agentic_eval.py --model openai/gpt-6-luna
```

## Evaluation

`run_eval.py` scores every instance with **Execution Accuracy (EX)** and **Data Match Accuracy (DMA)**;
`summarize_condition.py` reports both with 95% cluster-bootstrap confidence intervals over base questions.

- **EX:** the generated SQL executes without error within the timeout.
- **DMA:** compares returned values, not SQL strings. The answer matches when it contains the gold result:
  the same rows in any order, with every gold column present. Extra columns and a different column order are
  accepted, floats are rounded to two decimals, and column names are not compared. The rule is in
  `scripts/dma_eval.py`.

The prompt asks for raw SQL only. Responses are scored as returned: SQL inside a code fence is
extracted, and anything else (an explanation before the query, or a refusal) is executed as is and
usually fails. `summarize_condition.py` reports how many responses did not start with SQL, so this
can be reported alongside EX and DMA.

## Data sources

Ball-by-ball data: [Cricsheet](https://cricsheet.org). Ground-truth answers were cross-referenced against [ESPNcricinfo](https://www.espncricinfo.com) and
[Cricbuzz](https://www.cricbuzz.com). All data is publicly available sports statistics; no personally identifiable information is included.

## Citation

If you use CricBench, please cite:

```bibtex
@inproceedings{cricbench2026,
  title     = {CricBench: A Multilingual Benchmark for Evaluating LLMs in Cricket Analytics},
  author    = {Agarwal, Parth and Shah, Dhruv and Kommuri, Navya and Singhal, Prisha and Garg, Trizal and Devraj, Vaibhav and Challa, Jagat Sesh and Sinha, Yash and Mandal, Murari and Kumar, Dhruv},
  booktitle = {Conference for AI Scientists (CAISc)},
  year      = {2026}
}
```

*The first five authors contributed equally.*

## License

Code is released under the [MIT License](LICENSE). The question-and-SQL dataset is released for research use under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); please cite the paper above when using it. The databases
are derived from Cricsheet match data, which Cricsheet publishes under the
[Open Data Commons Attribution License v1.0](https://opendatacommons.org/licenses/by/1-0/), and are distributed
under the same license: cricket data provided by Cricsheet (https://cricsheet.org).
