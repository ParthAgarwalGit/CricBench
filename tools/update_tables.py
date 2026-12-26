#!/usr/bin/env python3
"""
Recompute the score tables in README.md and results/final_test_summary.md from the final
result files. Rows and notes stay as they are; only the numbers are replaced.

Usage (needs numpy):
    python tools/update_tables.py            # list the rows that do not match the files
    python tools/update_tables.py --write    # update them

Without --write the exit code is 1 if a row differs. The intervals are 95% bootstrap intervals
that resample the base questions (10,000 resamples, seed 7).
"""

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ("test", "odi", "t20i", "ipl")
LANGUAGES = ("english", "hindi", "punjabi", "telugu")
# Table label -> (folder in results/, name in the file)
MODELS = {
    "GPT-6.2 Sol": ("gpt-6.2-sol", "gpt-6.2-sol"),
    "GPT-6 Luna": ("gpt-6-luna", "gpt-6-luna"),
    "GPT-6 Luna, agentic": ("agentic_gpt-6-luna", "gpt-6-luna_agentic"),
    "GPT-6 Luna agentic": ("agentic_gpt-6-luna", "gpt-6-luna_agentic"),
    "Claude Sonnet 5.5": ("claude-sonnet-5.5", "claude-sonnet-5.5"),
    "Claude Haiku 4.5": ("claude-haiku-4.5", "claude-haiku-4.5"),
    "DeepSeek V4-Pro": ("deepseek-v4-pro", "deepseek-v4-pro"),
    "DeepSeek V4.1-Flash": ("deepseek-v4.1-flash-1214", "deepseek-v4.1-flash-1214"),
    "GPT-5.4 Mini": ("gpt-5.4-mini", "gpt-5.4-mini"),
    "GPT-5.4 Mini, high reasoning": ("gpt-5.4-mini", "gpt-5.4-mini_high"),
    "Qwen3-235B": ("qwen3-235b-a22b-2507", "qwen3-235b-a22b-2507"),
    "Gemma 2 9B": ("gemma-2-9b-it", "gemma-2-9b-it"),
    "Llama 3.1 8B": ("llama-3.1-8b-instruct", "llama-3.1-8b-instruct"),
}


def records(fmt, label, dk):
    folder, name = MODELS[label]
    path = ROOT / "results" / folder / f"final_{fmt}_{name}{'_dk' if dk else ''}.json"
    return json.loads(path.read_text(encoding="utf-8"))["records"] if path.exists() else None


def percent(rs, field="dma"):
    return f"{100 * sum(r[field] for r in rs) / len(rs):.1f}"


def gain(after, before):
    """Paired DMA gain with its bootstrap interval."""
    def key(r):
        return r["base_question_id"], r["language"]
    base, questions = {key(r): r["dma"] for r in before}, {}
    for r in after:
        questions.setdefault(r["base_question_id"], []).append(r["dma"] - base[key(r)])
    values = np.array([sum(q) for q in questions.values()]) / len(LANGUAGES)
    picks = np.random.default_rng(7).integers(0, len(values), (10_000, len(values)))
    low, high = np.percentile(values[picks].mean(axis=1) * 100, [2.5, 97.5])
    return f"{values.mean() * 100:+.1f} [{low:+.1f}, {high:+.1f}]"


def readme_row(section, cells):
    if cells[0] not in MODELS or len(cells) != 9:
        return None
    row = [cells[0]]
    for i, cell in enumerate(cells[1:]):
        rs = records(FORMATS[i // 2], cells[0], i % 2)
        row.append("–" if rs is None else ("≥" if cell.startswith("≥") else "") + percent(rs))
    return row


def summary_row(section, cells):
    if section == "## Single-shot" and cells[0] in MODELS:
        so, dk = records("test", cells[0], False), records("test", cells[0], True)
        return [cells[0], percent(so, "ex_correct"), percent(so), percent(dk, "ex_correct"), percent(dk), gain(dk, so)]
    if section.startswith("## Agentic") and cells[0] in ("SO", "DK"):
        single, agent = (records("test", m, cells[0] == "DK") for m in ("GPT-6 Luna", "GPT-6 Luna agentic"))

        def mean(field):
            return sum(r[field] for r in agent) / len(agent)
        return [cells[0], percent(single), percent(agent), gain(agent, single), percent(agent, "ex_correct"),
                f"{mean('llm_calls'):.1f}", f"{mean('sql_errors'):.2f}", f"{mean('output_tokens'):.0f}"]
    if section == "## DMA by language" and cells[0] in MODELS:
        rs = records("test", cells[0], cells[1] == "DK")
        return cells[:2] + [percent([r for r in rs if r["language"] == g]) for g in LANGUAGES]
    return None


def updated(path, make_row):
    """The file's text with recomputed rows, and the (old, new) rows that differ."""
    lines, section, changes = path.read_text(encoding="utf-8").split("\n"), "", []
    for i, line in enumerate(lines):
        if line.startswith("#"):
            section = line.strip()
        if not line.startswith("|"):
            continue
        row = make_row(section, [c.strip() for c in line.strip().strip("|").split("|")])
        new = row and "| " + " | ".join(row) + " |"
        if new and new != line:
            changes.append((line, new))
            lines[i] = new
    return "\n".join(lines), changes


TABLES = ((ROOT / "README.md", readme_row), (ROOT / "results" / "final_test_summary.md", summary_row))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true", help="update the files")
    args = ap.parse_args()
    total = 0
    for path, make_row in TABLES:
        text, changes = updated(path, make_row)
        total += len(changes)
        for old, new in changes:
            print(f"{path.relative_to(ROOT)}\n  - {old}\n  + {new}")
        if args.write and changes:
            path.write_text(text, encoding="utf-8")
    print(f"{total} row(s) {'updated' if args.write else 'differ'}.")
    raise SystemExit(1 if total and not args.write else 0)


if __name__ == "__main__":
    main()
