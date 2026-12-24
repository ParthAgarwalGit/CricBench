#!/usr/bin/env bash
# Run the domain-knowledge (DK) condition for all 4 cricket formats
# (CricBench/IPL, ODI, T20I, Test) against a local open-source model, one
# format at a time.

set -uo pipefail
cd "$(dirname "$0")" || exit 1

MODEL="${1:?Usage: ./run_dk_local.sh <model-slug>}"
# File-name form of the model, as run_eval.output_stem builds it: last part of the
# slug, ":" replaced by "-" (e.g. llama3.1:8b -> llama3.1-8b)
STEM="${MODEL##*/}"
STEM="${STEM//:/-}"
LOG="outputs/dk_local_run_${MODEL//[:\/]/_}.log"

BENCHMARKS=(ipl odi t20i test)

mkdir -p outputs
echo "=== RUN start: model=$MODEL $(date '+%F %T') ===" | tee -a "$LOG"

# --- Step 1: check the wiring (gold, database, prompts) of every format with a stub
# model. Dry runs write to outputs/dry_run/, so existing results are not touched. ---
for benchmark in "${BENCHMARKS[@]}"; do
  if ! python run_eval.py --benchmark "$benchmark" --dry-run --limit 1 \
      --dk --client local --model-slug "$MODEL" >> "$LOG" 2>&1; then
    echo "FAIL: dry-run wiring check failed for $benchmark. See $LOG" | tee -a "$LOG"
    exit 1
  fi
done
echo "OK: dry-run wiring check passed for all formats." | tee -a "$LOG"

# --- Step 2: real runs, one format at a time, repeated until every instance is answered.
# --resume keeps answers from an earlier run of this script. ---
for benchmark in "${BENCHMARKS[@]}"; do
  target=$(python count_genuine.py --benchmark "$benchmark" --expected) || exit 1
  echo "=== JOB start: benchmark=$benchmark target=$target $(date '+%F %T') ===" >> "$LOG"
  for pass in $(seq 1 40); do
    echo "--- pass $pass start $(date '+%F %T') ---" >> "$LOG"
    python run_eval.py --benchmark "$benchmark" --resume --dk \
      --client local --model-slug "$MODEL" >> "$LOG" 2>&1
    n=$(python count_genuine.py --model "$MODEL" --benchmark "$benchmark" --dk)
    echo "--- pass $pass done: ${n}/${target} genuine ($(date '+%T')) ---" | tee -a "$LOG"
    if [ "${n:-0}" -ge "$target" ]; then
      echo "JOB DONE: $benchmark at pass $pass" | tee -a "$LOG"
      break
    fi
    sleep 10
  done

  # Per-condition summary CSV
  python summarize_condition.py \
    --records "outputs/records/${STEM}_${benchmark}_dk.json" \
    --model "$MODEL" --benchmark "$benchmark" --dk >> "$LOG" 2>&1
done

echo "=== ALL DK JOBS FINISHED for model=$MODEL $(date '+%F %T') ===" | tee -a "$LOG"
echo "Per-condition results are in outputs/results/${STEM}_*_dk_results.csv"
echo "Full log: $LOG"
