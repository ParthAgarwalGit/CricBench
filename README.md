# CricBench

**A Multilingual Benchmark for Evaluating LLMs in Cricket Analytics**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](#license)

CricBench is the first Text-to-SQL benchmark designed specifically for **cricket analytics**. It evaluates the *intrinsic* SQL-generation ability of large language
models on specialized cricket data across four formats and four languages, under two prompting conditions: strict **schema-only** prompting (only the database
schema, no formulas or few-shot examples) and **schema+domain-knowledge (DK)** prompting (the same schema plus a compact block of cricket-specific facts).

- **630** expert-authored base questions → **2,642** evaluation instances
- **4 formats:** Test, ODI, T20I (international) and IPL (franchise)
- **4 languages:** English, and code-mixed **Hindi, Punjabi, Telugu** in their
  native Devanagari, Gurmukhi, and Telugu scripts
- Every gold query is hand-authored, cross-checked against [ESPNcricinfo](https://www.espncricinfo.com) / [Cricbuzz](https://www.cricbuzz.com), and signed off by a competitive-cricket domain expert

> **Key finding.** No single model dominates across formats, and even the best models show a stark gap between syntactic validity (frontier models exceed 98%
> execution) and semantic correctness (best single-format Data Match Accuracy 33.0%, and even the best schema+domain-knowledge configuration reaches only
> 30.7%) — evidence of a large domain-reasoning gap that a compact domain-knowledge prompt only partially closes.

---

## Repository structure

```
CricBench/
├── data/                        # Gold datasets (NL questions + gold SQL), one file per format
│   ├── full_datasets/
│   │   ├── test.json            #  169 base questions
│   │   ├── odi.json             #  100 base questions
│   │   ├── t20i.json            #  161 base questions
│   │   └── ipl.json             #  200 base questions (+ extra code-mixed HI/TE variants)
│   └── stratified_datasets/     #  ~50% subsets of the full datasets, used to evaluate frontier models
│       ├── test.json            #  85 base questions
│       ├── odi.json             #  50 base questions
│       ├── t20i.json            #  81 base questions
│       ├── ipl.json             #  100 base questions (+ extra code-mixed HI/TE variants)
│       └── manifest_stratified_seed42.json  # maps each question to its position in full_datasets/
├── schemas/                     # SQLite DDL, one file per database
│   ├── schema_ipl.sql
│   ├── schema_odi_wc.sql
│   ├── schema_t20I.sql
│   └── schema_tests.sql
├── evaluation_prompts/          # Schema+domain-knowledge (DK) system prompts, one per format
├── scripts/                     # Model clients, evaluation harness, and utilities
│   ├── config.yaml              #  dataset/DB/prompt paths, generation settings, timeouts, bootstrap settings
│   ├── run_eval.py              #  main harness: loads instances, calls the model, scores, checkpoints
│   ├── summarize_condition.py   #  EX / DMA with 95% CIs, overall and per language, for one run
│   ├── agentic_eval.py          #  agentic run (text2sql-framework tool loop), compared with a run_eval run
│   ├── stratify_datasets.py     #  builds data/stratified_datasets/ from data/full_datasets/
│   ├── run_dk_local.sh          #  drives a full DK evaluation (all 4 formats) against a local model server
│   ├── prompt_builder.py        #  builds schema-only / schema+DK system prompts (schema extracted live from the DB)
│   ├── cric_loader.py           #  loads CricBench gold queries, expands to language variants
│   ├── bird_loader.py           #  loads the BIRD dev set for the same-model BIRD comparison
│   ├── sql_extractor.py         #  cleans raw model output down to executable SQL
│   ├── db_exec.py               #  executes SQL read-only against the SQLite DB with a timeout
│   ├── dma_eval.py              #  DMA canonicalization and result-set matching
│   ├── scorer.py                #  scoring wrapper around dma_eval.py
│   ├── bootstrap_ci.py          #  cluster-bootstrap 95% confidence intervals
│   ├── classify_sql_features.py #  recomputes the gold-SQL feature statistics (paper Table 2)
│   ├── count_genuine.py         #  counts genuine (non-stub) completions in a checkpoint file
│   ├── report.py                #  builds result summaries/reports
│   ├── claude_client.py         #  Claude via the Claude Code CLI (`claude -p`)
│   ├── codex_client.py          #  OpenAI Responses API (OpenAI, or OpenRouter for any model it serves)
│   └── local_client.py          #  OpenAI-compatible chat-completions servers (Ollama, vLLM, ...)
├── results/                     # Per-model result files (schema-only and DK); see results/README.md
├── CITATION.cff
└── LICENSE
```

## Dataset

| Format | Base Q | Instances | Stratified base Q | Stratified instances |
|:------:|:------:|:---------:|:-----------------:|:--------------------:|
| Test   | 169    | 676       | 85                | 340                  |
| ODI    | 100    | 400       | 50                | 200                  |
| T20I   | 161    | 644       | 81                | 324                  |
| IPL    | 200    | 922       | 100               | 467                  |
| **Total** | **630** | **2,642** | **316**       | **1,331**            |

Accounting: 630 base × 4 languages = 2,520 variants, **+122** additional IPL
code-mixed Hindi/Telugu variants = 2,642.

The stratified subsets are drawn per format, stratified on the gold queries' SQL
feature categories (paper Table 2), with seed 42; see [`data/README.md`](data/README.md).
A question has a different position, and so a different `base_question_id`, in a
stratified file than in the full one; the manifest maps between them.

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

## Databases

The SQLite databases are built from publicly available ball-by-ball data from
[Cricsheet](https://cricsheet.org), using the DDL in [`schemas/`](schemas). They are hosted on
Hugging Face at [`navya-1927/cricbench_databases`](https://huggingface.co/datasets/navya-1927/cricbench_databases)
(`ipl.db`, `odi.db`, `t20_I.db`, `tests.db`). The harness downloads a database on first
use when its path in `scripts/config.yaml` is an `hf://` path, and reuses the cached copy afterwards.

## Running the evaluation

```bash
pip install pyyaml numpy huggingface_hub
cd scripts                       # all commands and config paths are relative to scripts/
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

# schema+domain knowledge, stratified subset
python run_eval.py --benchmark ipl --client codex --model-slug openai/gpt-6-luna --stratified --dk

# EX / DMA with 95% CIs for that run
python summarize_condition.py --model openai/gpt-6-luna --benchmark ipl --stratified --dk
```

- `--benchmark`: `ipl`, `odi`, `t20i`, `test` or `bird` (`cricbench` is accepted as the older name for `ipl`).
- `--stratified` runs on `data/stratified_datasets/`; `--dk` uses the DK prompt from `evaluation_prompts/`.
- `--resume` continues an interrupted run; `--limit N` stops after N new instances; `--dry-run` stubs the model.
- Each run writes `scripts/outputs/raw/<model>_<format>[_stratified][_dk].jsonl` (one line per
  instance, written as it goes) and `scripts/outputs/records/…json` (at the end). `scripts/outputs/`
  is not tracked; copy finished records into `results/<model>/`.
- `config.yaml` sets the generation settings: `codex` (`max_output_tokens`, which includes
  reasoning tokens, and `reasoning_effort`) and `local` (`max_tokens`, `temperature`). Responses that
  hit the output cap are recorded with `"truncated": true` and reported by `summarize_condition.py`.

To compare an agentic pipeline with a finished `run_eval.py` run on the same instances:

```bash
pip install "text2sql-framework[openai] @ git+https://github.com/Text2SqlAgent/text2sql-framework" pandas tabulate
python agentic_eval.py --model openai/gpt-6-luna --stratified
```

## Evaluation

`run_eval.py` scores every instance with **Execution Accuracy (EX)** and **Data Match Accuracy (DMA)**;
`summarize_condition.py` reports both with 95% cluster-bootstrap confidence intervals over base questions.

- **EX:** the generated SQL executes without error within the timeout.
- **DMA:** compares returned values (not SQL strings) using a tolerant canonicalization: multiset
  (order-insensitive) row comparison, float rounding to two decimals, and NULL/column-name normalization.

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