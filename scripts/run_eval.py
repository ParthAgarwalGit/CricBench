#!/usr/bin/env python3
"""
Main evaluation orchestrator.
- --dry-run: stub the model calls; writes to outputs/dry_run/, never to real results
- --resume: skip completed items via JSONL checkpoint; without it, an existing checkpoint is set aside
- Runs both CricBench and BIRD
"""

import argparse
import datetime
import json
import logging
import re
import sys
from pathlib import Path
from typing import List, Optional
import time

# Local imports
import yaml
from prompt_builder import build_prompts
from cric_loader import load_cricbench
from bird_loader import load_bird_full, stratified_sample_bird, prepare_bird_instances
from claude_client import (
    call_claude,
    check_cli_auth as check_claude_auth,
    SessionLimitError as ClaudeSessionLimitError,
)
from codex_client import (
    call_codex,
    check_cli_auth as check_codex_auth,
    SessionLimitError as CodexSessionLimitError,
)
from local_client import (
    call_local,
    check_cli_auth as check_local_auth,
    SessionLimitError as LocalSessionLimitError,
)
from sql_extractor import clean_sql
from db_exec import execute_sql, require_sqlite
from scorer import score_instance, aggregate_scores
from report import generate_report

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
# The clients log "Success on attempt 1" for every call; the per-instance line below
# replaces it. Their retry warnings and errors still show.
for _client_logger in ("codex_client", "claude_client", "local_client"):
    logging.getLogger(_client_logger).setLevel(logging.WARNING)

# Stop the run when the same exception repeats this many times in a row (e.g. a
# missing database), instead of logging it once per instance.
MAX_REPEATED_ERRORS = 5


def _fmt_duration(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}m" if h else f"{m}m{s:02d}s" if m else f"{s}s"


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def _seconds_until_reset(message: str, default: float = 300.0,
                         buffer: float = 30.0) -> float:
    m = re.search(r"reset[s]?\s+(\d{1,2})(?::(\d{2}))?\s*([ap]m)", message, re.I)
    if not m:
        retry = re.search(r"retry_after=(\d+(?:\.\d+)?)s", message, re.I)
        if retry:
            try:
                return max(60.0, float(retry.group(1)) + buffer)
            except Exception:
                return default
        retry = re.search(r"retry after (\d+(?:\.\d+)?)s", message, re.I)
        if retry:
            try:
                return max(60.0, float(retry.group(1)) + buffer)
            except Exception:
                return default
        return default
    hh = int(m.group(1))
    mm = int(m.group(2) or 0)
    ap = m.group(3).lower()
    if ap == "pm" and hh != 12:
        hh += 12
    if ap == "am" and hh == 12:
        hh = 0
    now = datetime.datetime.now()
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if target <= now:
        target += datetime.timedelta(days=1)
    secs = (target - now).total_seconds() + buffer
    if secs <= 0 or secs > 6 * 3600:
        return default
    return max(60.0, secs)


def _record_key(record: dict):
    """Derive the identity key for a record (question_id for BIRD,
    base_question_id+language+variant_num for CricBench)."""
    if "question_id" in record:
        return record["question_id"]
    return (record.get("base_question_id"), record.get("language"), record.get("variant_num"))


def load_checkpoint_records(checkpoint_path: str) -> List[dict]:
    """Load all records from a JSONL checkpoint, deduped by key (first occurrence wins)."""
    records = []
    seen = set()
    if Path(checkpoint_path).exists():
        with open(checkpoint_path, "r") as f:
            for line in f:
                if line.strip():
                    try:
                        record = json.loads(line)
                        key = _record_key(record)
                        if key not in seen:
                            seen.add(key)
                            records.append(record)
                    except Exception:
                        pass
    return records


def set_aside_checkpoint(checkpoint_path: Path) -> Optional[Path]:
    """Rename an existing checkpoint so a fresh run starts empty. Appending to it would
    leave two answers per instance, and --resume keeps the first, i.e. the old one."""
    if not checkpoint_path.exists():
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = checkpoint_path.with_name(f"{checkpoint_path.stem}.{stamp}.bak.jsonl")
    checkpoint_path.rename(backup)
    return backup


def append_checkpoint(checkpoint_path: str, record: dict) -> None:
    """Append record to JSONL checkpoint."""
    Path(checkpoint_path).parent.mkdir(parents=True, exist_ok=True)
    with open(checkpoint_path, "a") as f:
        f.write(json.dumps(record) + "\n")


# CricBench-shaped benchmarks: same loader (4-language variants, base_question_id
# clustering), same instance-key/record shape, just different db/gold/dk-prompt paths.
CRIC_FORMATS = {
    "ipl": {"db_key": "cric_db", "gold_key": "cric_gold", "dk_key": "dk_prompt_cric"},
    "odi": {"db_key": "odi_db", "gold_key": "odi_gold", "dk_key": "dk_prompt_odi"},
    "t20i": {"db_key": "t20i_db", "gold_key": "t20i_gold", "dk_key": "dk_prompt_t20i"},
    "test": {"db_key": "test_db", "gold_key": "test_gold", "dk_key": "dk_prompt_test"},
}
# Older name for the IPL format, still accepted on the command line.
BENCHMARK_ALIASES = {"cricbench": "ipl"}


def output_stem(model_slug: str, benchmark: str, suffix: str = "") -> str:
    """File name (without extension) for a run: <model>_<format>[_dk],
    the convention used in results/. Only the model part of a provider-prefixed slug
    is used ("openai/gpt-6-luna" gives "gpt-6-luna_ipl"), and ":" becomes "-" since
    Windows does not allow it in file names ("llama3.1:8b" gives "llama3.1-8b_ipl")."""
    return f"{model_slug.rsplit('/', 1)[-1].replace(':', '-')}_{benchmark}{suffix}"


def select_instances(instances: List[dict], only: str) -> List[dict]:
    """Keep the instances named in --only: comma-separated "<base_question_id>:<language>"
    or "<base_question_id>:<language>:<variant_num>" (e.g. "4:english,36:hindi"), for
    rerunning a few answers. Every name has to match an instance."""
    wanted = []
    for part in only.split(","):
        bits = part.strip().split(":")
        if len(bits) not in (2, 3) or not bits[0].strip().isdigit():
            raise ValueError(f"--only: cannot read {part!r}; use <id>:<language>[:<variant>]")
        wanted.append((int(bits[0]), bits[1].strip().lower(),
                       int(bits[2]) if len(bits) == 3 else None))

    def matches(inst, w):
        qid, lang, variant = w
        return (inst["base_question_id"] == qid and str(inst["language"]).lower() == lang
                and (variant is None or inst.get("variant_num") == variant))

    missing = [w for w in wanted if not any(matches(i, w) for i in instances)]
    if missing:
        raise ValueError(f"--only: no instance for {missing}")
    return [i for i in instances if any(matches(i, w) for w in wanted)]


CLIENT_IMPLS = {
    "claude": {
        "call": call_claude,
        "check": check_claude_auth,
        "limit_error": ClaudeSessionLimitError,
    },
    "codex": {
        "call": call_codex,
        "check": check_codex_auth,
        "limit_error": CodexSessionLimitError,
    },
    "local": {
        "call": call_local,
        "check": check_local_auth,
        "limit_error": LocalSessionLimitError,
    },
}


HF_PREFIX = "hf://"


def resolve_db_path(path: str) -> str:
    """
    Return a local path for a database.

    "hf://<owner>/<dataset>/<file>" (e.g. hf://navya-1927/cricbench_databases/ipl.db)
    is downloaded from that Hugging Face dataset on first use and cached by
    huggingface_hub. "<dataset>@<commit>" takes the file from that commit. A local path must already exist: sqlite3.connect would
    otherwise create an empty database and every query would fail.
    """
    if path.startswith(HF_PREFIX):
        from huggingface_hub import hf_hub_download

        owner, dataset, filename = path[len(HF_PREFIX):].split("/", 2)
        dataset, _, revision = dataset.partition("@")
        path = hf_hub_download(repo_id=f"{owner}/{dataset}", filename=filename, repo_type="dataset",
                               revision=revision or None)
    if not Path(path).is_file():
        raise FileNotFoundError(f"Database not found: {path}")
    # forward slashes: db_exec opens "file:<path>?mode=ro" as a SQLite URI
    return Path(path).as_posix()


_GOLD_CACHE = {}


def get_gold_rows(db_path: str, gold_sql: str, timeout_sec: float = 20.0) -> Optional[List]:
    """Execute gold SQL to get expected result set (once per query; failures cached too)."""
    key = (db_path, gold_sql)
    if key not in _GOLD_CACHE:
        _GOLD_CACHE[key] = execute_sql(db_path, gold_sql, timeout_sec=timeout_sec)
        if _GOLD_CACHE[key] is None:
            logger.warning(f"Gold SQL failed to execute (error or over {timeout_sec:g}s): {gold_sql[:100]}")
    return _GOLD_CACHE[key]


def _get_client_impl(client_name: str) -> dict:
    if client_name not in CLIENT_IMPLS:
        raise ValueError(f"Unknown client: {client_name}")
    return CLIENT_IMPLS[client_name]


def evaluate_benchmark(
    benchmark: str,
    config: dict,
    dry_run: bool = False,
    resume: bool = False,
    limit: Optional[int] = None,
    domain_knowledge: bool = False,
    client: str = "claude",
    model_slug: Optional[str] = None,
    only: Optional[str] = None,
) -> None:
    """
    Evaluate one benchmark (CricBench or BIRD).

    Args:
        benchmark: "ipl", "odi", "t20i", "test" or "bird" ("cricbench" = "ipl")
        config: Loaded config dict
        dry_run: If True, stub the model calls and write under outputs/dry_run/
        resume: If True, skip completed items from checkpoint
        limit: If set, stop after processing this many NEW instances this run
            (already-completed instances skipped via --resume don't count toward it)
    """
    benchmark = BENCHMARK_ALIASES.get(benchmark, benchmark)
    logger.info(f"Starting {benchmark.upper()} evaluation")
    logger.info(f"  dry_run={dry_run}, resume={resume}, client={client}")

    client_impl = _get_client_impl(client)
    call_model = client_impl["call"]
    # codex and local return (text, meta) with token usage and a truncation flag; their
    # generation settings come from config.yaml (defaults when absent)
    call_kwargs = {}
    if client == "codex":
        codex_cfg = config.get("codex", {})
        call_kwargs = {"max_output_tokens": codex_cfg.get("max_output_tokens", 4096),
                       "reasoning_effort": codex_cfg.get("reasoning_effort", "low"),
                       "return_meta": True}
        if codex_cfg.get("service_tier"):
            call_kwargs["service_tier"] = codex_cfg["service_tier"]
        logger.info(f"  max_output_tokens={call_kwargs['max_output_tokens']}, "
                    f"reasoning_effort={call_kwargs['reasoning_effort']}, "
                    f"service_tier={codex_cfg.get('service_tier') or 'default'}")
    elif client == "local":
        local_cfg = config.get("local", {})
        call_kwargs = {"max_tokens": local_cfg.get("max_tokens", 512),
                       "temperature": local_cfg.get("temperature", 0),
                       "return_meta": True}
        logger.info(f"  max_tokens={call_kwargs['max_tokens']}, temperature={call_kwargs['temperature']}")
    check_auth = client_impl["check"]
    limit_error = client_impl["limit_error"]
    if model_slug is None:
        if client == "claude":
            model_slug = config["model"]["slug"]
        elif client == "codex":
            model_slug = "gpt-5.4-mini"
        elif client == "local":
            raise ValueError(
                "--client local requires --model-slug (the exact model name your "
                "local server is serving, e.g. 'llama3.1:8b' for Ollama)"
            )

    # Setup paths
    outputs_dir = Path(config["paths"]["outputs"])
    if dry_run:  # stub answers must not reach a real checkpoint or records file
        outputs_dir = outputs_dir / "dry_run"
    outputs_dir.mkdir(parents=True, exist_ok=True)

    suffix = "_dk" if domain_knowledge else ""
    dk_prompt_path = None
    if domain_knowledge:
        dk_key = CRIC_FORMATS[benchmark]["dk_key"] if benchmark in CRIC_FORMATS else "dk_prompt_bird"
        dk_prompt_path = config["paths"].get(dk_key)
        if not dk_prompt_path:
            raise ValueError(f"--dk set but config paths.{dk_key} is not configured")
        if not Path(dk_prompt_path).exists():
            raise FileNotFoundError(f"DK prompt file not found: {dk_prompt_path}")
        logger.info(f"Domain-knowledge mode ON -> prompt: {dk_prompt_path}")

    if benchmark in CRIC_FORMATS:
        raw_checkpoint = outputs_dir / "raw" / f"{output_stem(model_slug, benchmark, suffix)}.jsonl"
        records_file = outputs_dir / "records" / f"{output_stem(model_slug, benchmark, suffix)}.json"
        db_path = resolve_db_path(config["paths"][CRIC_FORMATS[benchmark]["db_key"]])
        logger.info(f"Database: {db_path}")
        gold_key = CRIC_FORMATS[benchmark]["gold_key"]
        gold_path = config["paths"].get(gold_key)
        if not gold_path:
            raise ValueError(f"config paths.{gold_key} is not configured")
        logger.info(f"Gold file: {gold_path}")

        # Load instances
        instances = load_cricbench(gold_path, db_path)
        logger.info(f"Loaded {len(instances)} {benchmark.upper()} instances")
        if only:
            instances = select_instances(instances, only)
            logger.info(f"--only: running {len(instances)} instances")

    elif benchmark == "bird":
        raw_checkpoint = outputs_dir / "raw" / f"{output_stem(model_slug, 'bird', suffix)}.jsonl"
        records_file = outputs_dir / "records" / f"{output_stem(model_slug, 'bird', suffix)}.json"

        # Load and filter BIRD data
        dev_path = config["paths"]["bird_dev"]
        bird_databases_dir = config["paths"]["bird_databases"]

        full_questions = load_bird_full(dev_path, bird_databases_dir)
        sampled_questions, question_ids = stratified_sample_bird(
            full_questions,
            n_samples=config["bird"]["subset_size"],
            stratify_by=config["bird"]["stratify_by"],
            seed=config["bird"]["seed"],
        )

        # Save manifest
        manifest_path = outputs_dir / "manifest_bird_n400_seed42.json"
        with open(manifest_path, "w") as f:
            json.dump(question_ids, f, indent=2)
        logger.info(f"Saved BIRD manifest to {manifest_path}")

        # Prepare instances
        instances = prepare_bird_instances(sampled_questions, bird_databases_dir)
        logger.info(f"Prepared {len(instances)} BIRD instances")

    else:
        raise ValueError(f"Unknown benchmark: {benchmark}")

    # Preflight: fail fast if the selected client can't reach the model, instead of
    # writing a whole run of "Model call failed" records (which --resume would
    # then skip). Skipped in dry-run since no real calls are made.
    if not dry_run:
        auth_err = check_auth(
            model_slug=model_slug,
            timeout_sec=config["timeouts"]["claude_subprocess_sec"],
        )
        if auth_err:
            low = auth_err.lower()
            if any(
                kw in low
                for kw in [
                    "session limit",
                    "usage limit",
                    "rate limit",
                    "quota",
                    "too many requests",
                ]
            ):
                # Transient: not an auth problem. The eval loop pauses/retries.
                logger.warning(
                    f"Session limit active at preflight ({auth_err}); "
                    "proceeding — the run will pause and retry until it resets."
                )
            else:
                if client == "claude":
                    hint = "Authenticate the CLI (run `claude` then /login, or set ANTHROPIC_API_KEY) and re-run."
                elif client == "codex":
                    hint = "Set OPENAI_API_KEY (and optional OPENAI_BASE_URL) and re-run."
                else:
                    hint = (
                        "Start your local inference server and confirm it's serving "
                        f"model '{model_slug}' at LOCAL_MODEL_BASE_URL "
                        "(default http://localhost:11434/v1, i.e. `ollama serve`)."
                    )
                raise RuntimeError(f"`{client}` is not usable: {auth_err}. {hint}")

    # Start from the completed records when resuming, so the final records file holds
    # them as well as the new ones.
    records = load_checkpoint_records(str(raw_checkpoint)) if resume else []
    completed_keys = {_record_key(r) for r in records}
    if resume:
        logger.info(f"Resuming: {len(completed_keys)} already completed")
    elif dry_run:
        raw_checkpoint.unlink(missing_ok=True)  # stub answers only
    else:
        backup = set_aside_checkpoint(raw_checkpoint)
        if backup:
            logger.warning(f"Starting over without --resume; the previous checkpoint is kept as {backup}")

    # Evaluation loop
    errors = 0
    gold_failed = set()
    new_processed = 0
    n_todo = sum(1 for inst in instances if _record_key(inst) not in completed_keys)
    if limit is not None:
        n_todo = min(n_todo, limit)
    logger.info(f"{n_todo} instances to run")
    run_start = time.monotonic()
    last_error, repeated_errors, fatal = None, 0, None

    def log_instance(label: str, outcome: str, started: float) -> None:
        attempted = new_processed + errors
        elapsed = time.monotonic() - run_start
        eta = elapsed / attempted * max(n_todo - attempted, 0) if attempted else 0
        running = ""
        if records:
            agg = aggregate_scores(records)
            running = (f" | EX {agg['ex_accuracy'] * 100:.1f}% DMA {agg['dma_accuracy'] * 100:.1f}%"
                       f" over {agg['n_total']}")
        logger.info(f"[{attempted}/{n_todo}] {label:<18} {outcome:<14} "
                    f"{time.monotonic() - started:5.1f}s{running} | ETA {_fmt_duration(eta)}")

    for instance in instances:
        if limit is not None and new_processed >= limit:
            logger.info(f"Reached --limit {limit} new instances, stopping")
            break

        # Get instance key
        if benchmark in CRIC_FORMATS:
            instance_key = (instance["base_question_id"], instance["language"], instance.get("variant_num"))
        else:
            instance_key = instance["question_id"]

        # Skip if already completed (resume)
        if resume and instance_key in completed_keys:
            logger.debug(f"Skipping completed: {instance_key}")
            continue

        if benchmark in CRIC_FORMATS:
            label = f"q{instance['base_question_id']} {instance['language']}" + (
                f" v{instance['variant_num']}" if instance.get("variant_num") else "")
        else:
            label = f"bird {instance['question_id']}"
        started = time.monotonic()

        try:
            # Build prompts
            question = instance["question"]
            db_path = instance["db_path"]
            system_prompt, user_prompt = build_prompts(
                question, db_path, benchmark=benchmark, dk_prompt_path=dk_prompt_path
            )

            # Get gold result rows. If the gold query fails or times out, skip the instance
            # before calling the model: scoring against [] would mark every answer wrong.
            # It is not recorded, so --resume runs it once the gold query is fixed.
            gold_rows = get_gold_rows(db_path, instance["gold_sql"],
                                      timeout_sec=config["timeouts"]["sql_execution_sec"])
            if gold_rows is None:
                gold_failed.add(label.split()[0] if benchmark in CRIC_FORMATS else label)
                raise RuntimeError(f"{label}: gold SQL failed or timed out; skipped, not scored "
                                   f"(check it with check_gold.py)")

            meta = {}
            if dry_run:
                raw_response = "SELECT 1"
                logger.debug("[DRY-RUN] Stubbed response")
            else:
                raw_response = None
                limit_waits = 0
                while True:
                    try:
                        raw_response = call_model(
                            user_prompt,
                            system_prompt,
                            model_slug=model_slug,
                            timeout_sec=config["timeouts"]["claude_subprocess_sec"],
                            max_retries=config["retry"]["max_attempts"],
                            backoff_factor=config["retry"]["backoff_factor"],
                            **call_kwargs,
                        )
                        if isinstance(raw_response, tuple):
                            raw_response, meta = raw_response
                        break
                    except limit_error as e:
                        limit_waits += 1
                        if limit_waits > 8:
                            logger.error(
                                f"Session limit still active after {limit_waits} "
                                f"waits; leaving {instance_key} for a later resume"
                            )
                            raw_response = None
                            break
                        wait_s = _seconds_until_reset(str(e))
                        logger.warning(
                            f"Pro session limit reached ({e}); pausing {wait_s:.0f}s "
                            f"(wait #{limit_waits}) then retrying the same instance"
                        )
                        time.sleep(wait_s)

            if raw_response is None:
                # Infrastructure failure (e.g. repeated timeout), NOT a wrong
                # answer. Do not record it — leaving it un-checkpointed means the
                # next --resume pass retries it.
                errors += 1
                log_instance(label, "NO RESPONSE", started)
                continue

            # Extract SQL
            extracted_sql = clean_sql(raw_response)

            # Execute predicted SQL. No SQL counts as a failure: SQLite runs an
            # empty string without error and returns [], which would score as EX=1.
            pred_rows = execute_sql(
                db_path,
                extracted_sql,
                timeout_sec=config["timeouts"]["sql_execution_sec"],
            ) if extracted_sql and extracted_sql.strip() else None

            # Score
            scores = score_instance(pred_rows, gold_rows)

            # Build record
            record = {
                **({"base_question_id": instance["base_question_id"], "language": instance["language"],
                    "variant_num": instance.get("variant_num")}
                   if benchmark in CRIC_FORMATS else {"question_id": instance["question_id"]}),
                # stored in full: a clipped copy hides whether the model stopped early
                "raw_response": raw_response,
                "extracted_sql": extracted_sql,
                **scores,
                **meta,  # codex: truncated, input_tokens, output_tokens, reasoning_tokens
                "timestamp": time.time(),
            }

            records.append(record)
            append_checkpoint(str(raw_checkpoint), record)
            new_processed += 1
            last_error, repeated_errors = None, 0
            log_instance(label, f"EX={scores['ex_correct']} DMA={scores['dma_correct']}"
                         + (" CUT" if meta.get("truncated") else ""), started)

        except Exception as e:
            errors += 1
            logger.error(f"Exception processing {instance_key}: {e}")
            repeated_errors = repeated_errors + 1 if str(e) == last_error else 1
            last_error = str(e)
            if repeated_errors >= MAX_REPEATED_ERRORS:
                fatal = (f"Stopping: the same error occurred {repeated_errors} times in a row "
                         f"({last_error}). Fix it and rerun with --resume.")
                logger.error(fatal)
                break

    # Aggregate and save records
    logger.info(f"Evaluation complete: {len(records)} scored, {errors} errors")
    if gold_failed:
        logger.error(f"Skipped, gold SQL failed or timed out: {', '.join(sorted(gold_failed))}. "
                     f"Fix those gold queries (python check_gold.py), then rerun with --resume.")
    agg = aggregate_scores(records)
    logger.info(f"Final {benchmark.upper()} DMA accuracy: {agg['dma_accuracy']:.3f}")
    n_cut = sum(1 for r in records if r.get("truncated"))
    if n_cut:
        logger.warning(f"{n_cut} of {len(records)} responses hit the output cap and were cut off "
                       f"(marked CUT above, \"truncated\": true in the records); consider raising "
                       f"the output cap in config.yaml (codex.max_output_tokens / local.max_tokens)")

    records_file.parent.mkdir(parents=True, exist_ok=True)
    with open(records_file, "w") as f:
        json.dump(records, f, indent=2)
    logger.info(f"Records saved to {records_file}")
    if fatal:
        raise RuntimeError(fatal)

    # The BIRD-vs-CricBench report compares full-set, schema-only runs, so it is skipped
    # for --dk and --dry-run.
    if (
        not domain_knowledge
        and not dry_run
        and benchmark == "ipl"
        and client == "claude"
        and model_slug == config["model"]["slug"]
    ):
        cric_records = records_file.parent / f"{output_stem(model_slug, 'ipl')}.json"
        bird_records = records_file.parent / f"{output_stem(model_slug, 'bird')}.json"
        if cric_records.exists() and bird_records.exists():
            logger.info("Both benchmarks complete, generating report...")
            generate_report(str(cric_records), str(bird_records), str(outputs_dir), model_name=model_slug)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="CricBench + BIRD evaluation harness"
    )
    parser.add_argument(
        "--benchmark",
        choices=["bird", "ipl", "odi", "t20i", "test", *BENCHMARK_ALIASES],
        required=True,
        help="Which benchmark to evaluate",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Stub model client calls (test only); writes to outputs/dry_run/",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip completed items from checkpoint (without it, an existing checkpoint is set aside)",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config file",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Stop after processing this many NEW instances this run "
             "(instances skipped via --resume don't count toward it)",
    )
    parser.add_argument(
        "--dk",
        action="store_true",
        help="Use the domain-knowledge prompt (external cricket knowledge + "
             "schema) instead of the schema-only baseline. Writes to separate "
             "*_dk checkpoint/records files, preserving the baseline.",
    )
    parser.add_argument(
        "--client",
        choices=["claude", "codex", "local"],
        default="claude",
        help="Which model client to use",
    )
    parser.add_argument(
        "--only",
        default=None,
        help="Run only these CricBench instances: comma-separated "
             "<base_question_id>:<language>[:<variant_num>], e.g. 4:english,36:hindi",
    )
    parser.add_argument(
        "--model-slug",
        default=None,
        help="Model slug to send to the client (defaults by client)",
    )

    args = parser.parse_args()
    require_sqlite()

    try:
        config = load_config(args.config)
        evaluate_benchmark(
            args.benchmark,
            config,
            dry_run=args.dry_run,
            resume=args.resume,
            limit=args.limit,
            domain_knowledge=args.dk,
            client=args.client,
            model_slug=args.model_slug,
            only=args.only,
        )
        logger.info("Evaluation succeeded")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
