#!/usr/bin/env python3
"""
Run a CricBench format through OpenRouter's Batch API (about half the sync price,
results within 24 hours), with the same prompts, settings and scoring as run_eval.py
--client codex.

    export OPENROUTER_API_KEY=...     # or OPENAI_API_KEY
    python batch_eval.py submit  --config config_mini_high.yaml --model openai/gpt-5.4-mini --benchmark t20i [--dk] [--only 4:english]
    python batch_eval.py collect --config config_mini_high.yaml --model openai/gpt-5.4-mini --benchmark t20i [--dk] [--only 4:english]

submit --dry-run writes the request file and sends nothing. submit refuses to send a
second batch for the same run while one is recorded (--force sends another).
collect prints the batch status; once it is completed it scores every answer and
writes outputs/records/<model>_<format>[_dk][_only].json, like run_eval.py.
"""

import argparse
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import List, Optional

from codex_client import _extract_response_text, _response_meta
from cric_loader import load_cricbench
from db_exec import execute_sql, require_sqlite
from prompt_builder import build_prompts
from run_eval import (CRIC_FORMATS, get_gold_rows, load_config, output_stem,
                      resolve_db_path, select_instances)
from scorer import aggregate_scores, score_instance
from sql_extractor import clean_sql

logger = logging.getLogger("batch_eval")
BATCH_URL = os.environ.get("OPENROUTER_BATCH_URL", "https://openrouter.ai/api/v1/batches")


def custom_id(instance: dict) -> str:
    return f"{instance['base_question_id']}|{instance['language']}|{instance.get('variant_num') or 0}"


def key_from_custom_id(cid: str) -> tuple:
    qid, lang, variant = cid.split("|")
    return int(qid), lang, (int(variant) or None)


def build_batch(instances: List[dict], benchmark: str, model: str, codex_cfg: dict,
                dk_prompt_path: Optional[str]) -> dict:
    """The batch body: one Responses API request per instance, with run_eval's prompts and
    codex settings. No temperature is sent. endpoint and model come before requests,
    as the Batch API requires."""
    requests = []
    for inst in instances:
        system_prompt, user_prompt = build_prompts(
            inst["question"], inst["db_path"], benchmark=benchmark, dk_prompt_path=dk_prompt_path)
        requests.append({"custom_id": custom_id(inst), "body": {
            "instructions": system_prompt,
            "input": user_prompt,
            "max_output_tokens": codex_cfg.get("max_output_tokens", 4096),
            "reasoning": {"effort": codex_cfg.get("reasoning_effort", "low")},
        }})
    return {"endpoint": "/v1/responses", "model": model, "requests": requests}


def score_results(batch: dict, instances: List[dict], sql_timeout: float) -> tuple:
    """Records for the batch's answered requests, in instance order, and the instances
    that came back with an error or no answer, in --only form."""
    by_key = {(i["base_question_id"], i["language"], i.get("variant_num")): i for i in instances}
    rows = {r["custom_id"]: r for r in batch.get("results") or []}
    records, failed = [], []
    for inst in instances:
        row = rows.get(custom_id(inst))
        body = ((row or {}).get("response") or {}).get("body")
        name = f"{inst['base_question_id']}:{inst['language']}" + (
            f":{inst['variant_num']}" if inst.get("variant_num") else "")
        if not row or row.get("error") or not body:
            failed.append(name)
            continue
        text = _extract_response_text(body)
        meta = _response_meta(body)
        if not text and not meta["truncated"]:
            failed.append(name)
            continue
        gold_rows = get_gold_rows(inst["db_path"], inst["gold_sql"], timeout_sec=sql_timeout)
        if gold_rows is None:
            failed.append(name)
            logger.error(f"{name}: gold SQL failed or timed out; not scored")
            continue
        sql = clean_sql(text)
        pred_rows = execute_sql(inst["db_path"], sql, timeout_sec=sql_timeout) if sql and sql.strip() else None
        records.append({
            "base_question_id": inst["base_question_id"], "language": inst["language"],
            "variant_num": inst.get("variant_num"),
            "raw_response": text, "extracted_sql": sql,
            **score_instance(pred_rows, gold_rows), **meta,
            "generation_id": body.get("id"), "timestamp": time.time(),
        })
    assert all(k in by_key for k in map(key_from_custom_id, rows)), "results for unknown instances"
    return records, failed


def _api(method: str, url: str, payload: Optional[dict] = None) -> dict:
    key = (os.environ.get("OPENROUTER_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise SystemExit("Set OPENROUTER_API_KEY (an OpenRouter key)")
    req = urllib.request.Request(url, method=method,
                                 data=json.dumps(payload).encode() if payload is not None else None,
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} from {url}: {e.read().decode(errors='replace')[:1000]}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["submit", "collect"])
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--model", required=True, help="OpenRouter model slug, e.g. openai/gpt-5.4-mini")
    p.add_argument("--benchmark", choices=sorted(CRIC_FORMATS), required=True)
    p.add_argument("--dk", action="store_true")
    p.add_argument("--only", default=None, help="<id>:<language>[:<variant>], comma-separated")
    p.add_argument("--dry-run", action="store_true", help="submit: write the request file, send nothing")
    p.add_argument("--force", action="store_true", help="submit: send even if a batch is recorded")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    require_sqlite()

    config = load_config(args.config)
    fmt = CRIC_FORMATS[args.benchmark]
    dk_prompt_path = config["paths"][fmt["dk_key"]] if args.dk else None
    instances = load_cricbench(config["paths"][fmt["gold_key"]],
                               resolve_db_path(config["paths"][fmt["db_key"]]))
    if args.only:
        instances = select_instances(instances, args.only)
    stem = output_stem(args.model, args.benchmark, ("_dk" if args.dk else "") + ("_only" if args.only else ""))
    out = Path(config["paths"]["outputs"])
    state_file = out / "batches" / f"{stem}.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(state_file.read_text()) if state_file.exists() else {}

    if args.action == "submit":
        if state.get("batch_id") and not args.force and not args.dry_run:
            raise SystemExit(f"A batch is already recorded for {stem} ({state['batch_id']}); "
                             f"run collect, or pass --force to send another")
        batch = build_batch(instances, args.benchmark, args.model, config.get("codex", {}), dk_prompt_path)
        request_file = state_file.with_suffix(".request.json")
        request_file.write_text(json.dumps(batch))
        logger.info(f"{len(batch['requests'])} requests, {request_file.stat().st_size / 1e6:.1f} MB -> {request_file}")
        if args.dry_run:
            return
        resp = _api("POST", BATCH_URL, batch)
        state = {"batch_id": resp["id"], "submitted_at": time.time(), "n_requests": len(batch["requests"]),
                 "model": args.model, "codex": config.get("codex", {})}
        state_file.write_text(json.dumps(state, indent=2))
        logger.info(f"Submitted {resp['id']} ({resp.get('status')}); state in {state_file}")
        return

    if not state.get("batch_id"):
        raise SystemExit(f"No batch recorded for {stem}; submit first")
    batch = _api("GET", f"{BATCH_URL}/{state['batch_id']}")
    logger.info(f"{state['batch_id']}: {batch.get('status')} {batch.get('request_counts')}")
    if batch.get("status") != "completed":
        return
    (state_file.with_suffix(".results.json")).write_text(json.dumps(batch))
    records, failed = score_results(batch, instances, config["timeouts"]["sql_execution_sec"])
    records_file = out / "records" / f"{stem}.json"
    records_file.parent.mkdir(parents=True, exist_ok=True)
    records_file.write_text(json.dumps(records, indent=2))
    agg = aggregate_scores(records) if records else {}
    state.update({"collected_at": time.time(), "usage": batch.get("usage"), "failed": failed})
    state_file.write_text(json.dumps(state, indent=2))
    logger.info(f"{len(records)} scored, DMA {agg.get('dma_accuracy', 0):.3f}, "
                f"{sum(r['truncated'] for r in records)} cut off, cost {(batch.get('usage') or {}).get('cost')}")
    logger.info(f"Records saved to {records_file}")
    if failed:
        logger.warning(f"{len(failed)} without an answer; resend with --only {','.join(failed)}")


if __name__ == "__main__":
    sys.exit(main())
