#!/usr/bin/env python3
"""
Agentic run on a CricBench format, schema-only or (--dk) domain-knowledge condition,
compared against the matching non-agentic run produced by run_eval.py. Lives in
scripts/ next to it.

The agentic side is text2sql-framework's own loop and tracer.

Defaults mirror run_eval.py: the database and gold file come from config.yaml
(--stratified picks the stratified gold file), and the non-agentic records are read
from outputs/records/<model>_<format>[_stratified][_dk].json, the file run_eval writes.

What the agent is told, on top of the framework's own system prompt:
  schema-only     the schema prompt's IMPORTANT hints; the schema itself only with
                  --agentic-schema (otherwise the agent looks it up with its tool)
  --dk            the same DK prompt run_eval --dk uses, schema included, minus its
                  "Output ONLY raw SQL" sentence (the framework asks for a ```sql block)

Run from scripts/, after run_eval.py has produced the non-agentic records:
  pip install "text2sql-framework[openai] @ git+https://github.com/Text2SqlAgent/text2sql-framework" pandas tabulate numpy pyyaml huggingface_hub
  export OPENAI_BASE_URL=https://openrouter.ai/api/v1   # OpenRouter key; omit for an OpenAI key
  export OPENAI_API_KEY=sk-or-...
  python agentic_eval.py --model openai/gpt-6-luna --stratified
  python agentic_eval.py --model openai/gpt-6-luna --stratified --dk
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import event
import text2sql.tools as t2s_tools
from text2sql import TextSQL

from bootstrap_ci import bootstrap_metric, load_results
from cric_loader import load_cricbench
from db_exec import execute_sql
from prompt_builder import build_prompts, get_schema_ddl
from run_eval import (BENCHMARK_ALIASES, CRIC_FORMATS, MAX_REPEATED_ERRORS, _fmt_duration, get_gold_rows,
                      load_config, output_stem, resolve_db_path)
from scorer import aggregate_scores, score_instance
from sql_extractor import clean_sql

LANGS = ["english", "hindi", "punjabi", "telugu"]
logger = logging.getLogger("agentic_eval")  # same format as run_eval (set up on its import)
KEY = ["base_question_id", "language", "variant_num"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--benchmark", default="ipl", choices=[*CRIC_FORMATS, *BENCHMARK_ALIASES],
                    help="as in run_eval.py (cricbench = ipl)")
    ap.add_argument("--stratified", action="store_true",
                    help="use the stratified gold file and *_stratified non-agentic records, as in run_eval.py")
    ap.add_argument("--model", default="openai/gpt-6-luna",
                    help="same slug as run_eval.py's --model-slug (OpenRouter: openai/gpt-6-luna)")
    ap.add_argument("--limit", type=int, default=15, help="first N base questions; 0 = all")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--db", help="override config.yaml's database (local path or hf://...)")
    ap.add_argument("--queries", help="override config.yaml's gold file")
    ap.add_argument("--non-agentic-results",
                    help="override the run_eval records file (JSON array or JSONL checkpoint)")
    ap.add_argument("--agentic-schema", action="store_true",
                    help="also give the agent the live schema DDL up front (schema-only condition)")
    ap.add_argument("--dk", action="store_true",
                    help="domain-knowledge condition: the agent gets run_eval's DK prompt (schema included) "
                         "and is compared with the *_dk non-agentic records")
    ap.add_argument("--max-rows-shown", type=int, default=100,
                    help="rows of each execute_sql result the agent sees (scoring always uses all rows); "
                         "0 = no cap")
    ap.add_argument("--out", help="output folder (default outputs/agentic/<model>_<format>[_stratified])")
    ap.add_argument("--fresh", action="store_true", help="discard earlier agentic results in --out")
    args = ap.parse_args()

    logging.getLogger("httpx2").setLevel(logging.WARNING)  # one INFO line per API call otherwise
    logging.getLogger("httpx").setLevel(logging.WARNING)
    cfg = load_config(args.config)
    sql_timeout = cfg["timeouts"]["sql_execution_sec"]
    boot = {k: cfg["bootstrap"][k] for k in ("n_resamples", "seed", "alpha")}

    # Same paths and file naming as run_eval.py
    args.benchmark = BENCHMARK_ALIASES.get(args.benchmark, args.benchmark)
    fmt = CRIC_FORMATS[args.benchmark]
    if args.dk and args.agentic_schema:
        raise SystemExit("--agentic-schema has no effect with --dk: the DK prompt already contains the schema.")
    suffix = ("_stratified" if args.stratified else "") + ("_dk" if args.dk else "")
    outputs = Path(cfg["paths"]["outputs"])
    args.queries = args.queries or cfg["paths"][fmt["stratified_gold_key" if args.stratified else "gold_key"]]
    args.non_agentic_results = (args.non_agentic_results
                                or outputs / "records" / f"{output_stem(args.model, args.benchmark, suffix)}.json")
    if not Path(args.non_agentic_results).is_file():  # check before spending any API calls
        raise SystemExit(f"Non-agentic records not found: {args.non_agentic_results}\n"
                         f"Run run_eval.py --benchmark {args.benchmark} --model-slug {args.model}"
                         f"{' --stratified' if args.stratified else ''}{' --dk' if args.dk else ''} first, or pass --non-agentic-results.")
    limit = args.limit or float("inf")

    # agentic folder: <model>_<format>[_stratified][_dk][_schema]; _schema = --agentic-schema
    out = Path(args.out) if args.out else (outputs / "agentic" / (
        output_stem(args.model, args.benchmark, suffix) + ("_schema" if args.agentic_schema else "")))
    out.mkdir(parents=True, exist_ok=True)
    results_path = out / "agentic_records.jsonl"
    if args.fresh:
        results_path.unlink(missing_ok=True)
        (out / "agentic_traces.jsonl").unlink(missing_ok=True)

    args.db = resolve_db_path(args.db or cfg["paths"][fmt["db_key"]])
    instances = [i for i in load_cricbench(args.queries, args.db) if i["base_question_id"] < limit]

    # ---------------- agent ----------------
    if args.dk:
        dk_path = cfg["paths"].get(fmt["dk_key"])
        if not dk_path or not Path(dk_path).is_file():
            raise SystemExit(f"DK prompt not found: {dk_path} (config.yaml paths.{fmt['dk_key']})")
        dk_prompt, _ = build_prompts("", args.db, dk_prompt_path=dk_path)
        raw_only = "Output ONLY raw SQL -- no markdown, no explanation, no commentary."
        if dk_prompt.count(raw_only) != 1:
            raise SystemExit(f"{dk_path}: expected one '{raw_only}' sentence")
        hints = dk_prompt.replace(raw_only, "").rstrip()
        logger.info(f"Domain-knowledge mode ON -> prompt: {dk_path}")
    else:
        schema_only_prompt, _ = build_prompts("", args.db)
        hints = "\n".join(l for l in schema_only_prompt.split("IMPORTANT:")[1].splitlines()
                          if l.startswith("- ") and "ONLY" not in l)
    engine = TextSQL(
        f"sqlite:///file:{Path(args.db).resolve().as_posix()}?mode=ro&uri=true",
        model=f"openai:{args.model}",
        instructions=hints,
        metadata_hint=get_schema_ddl(args.db) if args.agentic_schema else None,
        trace_file=str(out / "agentic_traces.jsonl"),
    )
    gen = engine.generator
    backend = gen.agent.backend
    backend._client = backend._client.with_options(max_retries=cfg["retry"]["max_attempts"])
    # Same per-call settings as run_eval's codex client (config.yaml "codex" section).
    # Calls that stop at the output cap (finish_reason "length") are counted per question.
    codex_cfg = cfg.get("codex", {})
    max_out, effort = codex_cfg.get("max_output_tokens", 512), codex_cfg.get("reasoning_effort", "low")
    logger.info(f"max_output_tokens={max_out}, reasoning_effort={effort} per model call")
    completions = backend._client.chat.completions
    _create = completions.create
    cut_calls = []

    def _create_with_settings(*a, **kw):
        resp = _create(*a, reasoning_effort=effort, max_completion_tokens=max_out, **kw)
        if resp.choices and resp.choices[0].finish_reason == "length":
            cut_calls.append(1)
        return resp

    completions.create = _create_with_settings

    # The framework returns every row of a tool query to the model (its prompt only asks for
    # LIMIT "when possible"), so one SELECT * on Deliveries could exceed the context window.
    # Show the first --max-rows-shown rows and the total; count capped results per question.
    _format_results = t2s_tools._format_results
    capped_results = []

    def _format_capped(rows):
        if not args.max_rows_shown or len(rows) <= args.max_rows_shown:
            return _format_results(rows)
        capped_results.append(len(rows))
        shown = _format_results(rows[:args.max_rows_shown]).rsplit("\n", 1)[0]
        return f"{shown}\n({len(rows)} rows; only the first {args.max_rows_shown} are shown)"

    t2s_tools._format_results = _format_capped
    logger.info(f"agent sees at most {args.max_rows_shown or 'all'} rows per query result")

    @event.listens_for(engine.db.engine, "before_cursor_execute")
    def _deadline(conn, *_):  # same limit as db_exec; the agent sees "SQL Error: interrupted"
        end = time.monotonic() + sql_timeout
        conn.connection.driver_connection.set_progress_handler(lambda: time.monotonic() > end, 20_000)

    records = load_results(str(results_path)) if results_path.exists() else []
    done = {tuple(r[k] for k in KEY) for r in records}
    todo = [i for i in instances if (i["base_question_id"], i["language"], i.get("variant_num")) not in done]
    logger.info(f"{len(todo)} instances to run ({len(instances) - len(todo)} already done)")
    run_start = time.monotonic()
    last_error, repeated_errors = None, 0

    def log_instance(n: int, label: str, outcome: str, started: float, agent: str = "") -> None:
        elapsed = time.monotonic() - run_start
        eta = elapsed / n * (len(todo) - n)
        scored = [r for r in records if r["base_question_id"] < limit]
        running = ""
        if scored:
            agg = aggregate_scores(scored)
            running = (f" | EX {agg['ex_accuracy'] * 100:.1f}% DMA {agg['dma_accuracy'] * 100:.1f}%"
                       f" over {agg['n_total']}")
        logger.info(f"[{n}/{len(todo)}] {label:<18} {outcome:<14} {agent:<29} "
                    f"{time.monotonic() - started:5.1f}s{running} | ETA {_fmt_duration(eta)}")

    gold_cache, gold_failed = {}, set()
    for n, inst in enumerate(todo, start=1):
        bid = inst["base_question_id"]
        rec = {"base_question_id": bid, "language": inst["language"], "variant_num": inst.get("variant_num")}
        label = f"q{bid} {inst['language']}" + (f" v{inst['variant_num']}" if inst.get("variant_num") else "")
        # run_eval's user message ends with "Output ONLY raw SQL."; the framework's own
        # prompt asks for the final query in a ```sql block, so leave that sentence out
        _, user_prompt = build_prompts(inst["question"], inst["db_path"])
        user_prompt = user_prompt.replace("\nOutput ONLY raw SQL.", "")
        if bid not in gold_cache:
            gold_cache[bid] = get_gold_rows(inst["db_path"], inst["gold_sql"], timeout_sec=sql_timeout)
        if gold_cache[bid] is None:  # as run_eval: never score against a failed gold query
            gold_failed.add(f"q{bid}")
            logger.error(f"{label}: gold SQL failed or timed out; skipped before calling the model, "
                         f"not scored (check it with check_gold.py)")
            continue
        started = time.monotonic()
        try:
            # TextSQL.ask() split into its three steps so the messages can be counted;
            # the tracer does not store the number of model calls.
            cut_calls.clear()
            capped_results.clear()
            gen.tracer.start_query(user_prompt)
            msgs = gen.agent.invoke({"messages": [{"role": "user", "content": user_prompt}]})["messages"]
            gen._parse_result(user_prompt, msgs)
        except Exception as exc:  # API failure after retries: not recorded, retried next run (as run_eval)
            error = f"{type(exc).__name__}: {exc}"
            logger.error(f"No response for {label}: {error}")
            repeated_errors = repeated_errors + 1 if error == last_error else 1
            last_error = error
            if repeated_errors >= MAX_REPEATED_ERRORS:
                raise SystemExit(f"Stopping: the same error occurred {repeated_errors} times in a row "
                                 f"({error}). Fix it and rerun; finished instances are kept.")
            log_instance(n, label, "NO RESPONSE", started)
            continue
        last_error, repeated_errors = None, 0
        tr = gen.tracer.traces[-1]
        capped = bool(getattr(msgs[-1], "tool_calls", None))
        raw = "" if capped else str(msgs[-1].content or "")
        sql = clean_sql(raw)
        # an empty string "executes" in SQLite and returns [], so treat no SQL as a failure
        pred_rows = execute_sql(inst["db_path"], sql, timeout_sec=sql_timeout) if sql else None
        rec.update(raw_response=raw, extracted_sql=sql,
                   **score_instance(pred_rows, gold_cache[bid]), timestamp=time.time(),
                   input_tokens=tr.input_tokens, output_tokens=tr.output_tokens,
                   llm_calls=sum(m.type == "ai" for m in msgs), retries=tr.sql_errors,
                   tool_calls=tr.total_tool_calls, schema_queries=tr.schema_queries,
                   hit_iteration_cap=capped, truncated=bool(cut_calls), truncated_calls=len(cut_calls),
                   capped_tool_results=len(capped_results),
                   latency_s=round(time.monotonic() - started, 2))
        with open(results_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        records.append(rec)
        log_instance(n, label, f"EX={rec['ex_correct']} DMA={rec['dma_correct']}", started,
                     f"calls={rec['llm_calls']} tools={rec['tool_calls']} retries={rec['retries']}"
                     + (f" CUT{len(cut_calls)}" if cut_calls else "")
                     + (f" ROWS{len(capped_results)}" if capped_results else "")
                     + (" CAP" if capped else ""))

    if gold_failed:
        logger.error(f"Skipped, gold SQL failed or timed out: {', '.join(sorted(gold_failed))}. "
                     f"Fix those gold queries (python check_gold.py), then rerun.")

    # ---------------- comparison ----------------
    def load(path, mode):
        df = pd.DataFrame(load_results(str(path)))
        df = df[df["base_question_id"] < limit].drop_duplicates(KEY)  # first wins, as run_eval
        return df.assign(mode=mode, variant_num=df["variant_num"].fillna(0))

    ag = load(results_path, "agentic")
    na = load(args.non_agentic_results, "non_agentic")
    # one model call per question, no tools, no retries; tokens and truncation only if the
    # records have them (run_eval records them for --client codex)
    na = na.assign(llm_calls=1, retries=0, tool_calls=0, schema_queries=0, hit_iteration_cap=False,
                   capped_tool_results=0)
    # records from older runs lack these fields: shown as n/a
    for d in (na, ag):
        for c in ("input_tokens", "output_tokens", "latency_s", "truncated", "capped_tool_results"):
            if c not in d:
                d[c] = float("nan")
    expected = {(i["base_question_id"], i["language"], i.get("variant_num") or 0) for i in instances}
    for name, d in (("non-agentic", na), ("agentic", ag)):
        missing = expected - set(map(tuple, d[KEY].values.tolist()))
        if missing:
            logger.warning(f"{name} records lack {len(missing)} of {len(expected)} instances "
                           f"(e.g. {sorted(missing)[:3]})")

    df = pd.concat([na, ag], ignore_index=True)
    df["total_tokens"] = df["input_tokens"] + df["output_tokens"]
    ci = lambda g, m: bootstrap_metric(g.to_dict("records"), m, "base_question_id", **boot)
    pct = lambda r: f"{100 * r['point_estimate']:.1f} [{100 * r['ci_low']:.1f}, {100 * r['ci_high']:.1f}]"
    num = lambda s, d=0: "n/a" if s.isna().all() else round(s.mean(), d) if d else int(round(s.mean()))

    rows, gap_rows = [], []
    paired = df.pivot_table(index=KEY, columns="mode", values=["ex_correct", "dma_correct"]).dropna()
    for m in ("ex_correct", "dma_correct"):
        paired[(f"{m}_gap", "")] = paired[(m, "agentic")] - paired[(m, "non_agentic")]
    paired.columns = ["_".join(filter(None, c)) for c in paired.columns]
    paired = paired.reset_index()

    for lang in ["all"] + LANGS:
        for mode in ("non_agentic", "agentic"):
            g = df[(df["mode"] == mode) & ((df["language"] == lang) | (lang == "all"))]
            if g.empty:
                continue
            rows.append({
                "language": lang, "mode": mode, "N": len(g), "base_q": g["base_question_id"].nunique(),
                "EX % [95% CI]": pct(ci(g, "ex_correct")), "DMA % [95% CI]": pct(ci(g, "dma_correct")),
                "avg in tok": num(g["input_tokens"]), "avg out tok": num(g["output_tokens"]),
                "avg total tok": num(g["total_tokens"]),
                "sum total tok": "n/a" if g["total_tokens"].isna().all() else int(g["total_tokens"].sum()),
                "avg LLM calls": num(g["llm_calls"], 2), "avg retries": num(g["retries"], 2),
                "avg tool calls": num(g["tool_calls"], 2), "avg schema queries": num(g["schema_queries"], 2),
                "cap hits": int(g["hit_iteration_cap"].sum()),
                "rows capped": "n/a" if g["capped_tool_results"].isna().all() else int(g["capped_tool_results"].fillna(0).sum()),
                "cut off": "n/a" if g["truncated"].isna().all() else int(g["truncated"].fillna(False).astype(bool).sum()),
                "avg latency s": num(g["latency_s"], 1),
            })
        g = paired[(paired["language"] == lang) | (lang == "all")]
        if not g.empty:
            gap_rows.append({"language": lang, "paired N": len(g),
                             "EX gap pts [95% CI]": pct(ci(g, "ex_correct_gap")),
                             "DMA gap pts [95% CI]": pct(ci(g, "dma_correct_gap"))})
    table, gaps = pd.DataFrame(rows), pd.DataFrame(gap_rows)

    md = "\n\n".join([
        f"# CricBench {args.benchmark}{suffix}, {'domain-knowledge' if args.dk else 'schema-only'}: agentic vs non-agentic ({args.model}, "
        f"{'all base questions' if args.limit == 0 else f'base questions 0–{args.limit - 1}'})",
        f"Non-agentic: `{args.non_agentic_results}` (run_eval.py). Instance-weighted; 95% CIs by cluster "
        f"bootstrap over base questions ({boot['n_resamples']} resamples, seed {boot['seed']}). "
        f"Agent given schema up front: {args.agentic_schema or args.dk}; rows shown per tool result: {args.max_rows_shown or 'all'}.",
        table.to_markdown(index=False),
        "## Agentic − non-agentic (paired by instance, cluster bootstrap)",
        gaps.to_markdown(index=False),
    ])
    (out / "summary.md").write_text(md, encoding="utf-8")
    table.to_csv(out / "summary.csv", index=False)
    gaps.to_csv(out / "summary_gaps.csv", index=False)
    print(md)


if __name__ == "__main__":
    main()