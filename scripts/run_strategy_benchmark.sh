#!/usr/bin/env bash
# v0.3 strategy benchmark on warehouse-policy-v1 with BM25 retrieval: react (baseline, already
# in results/rag), retrieve-then-act and act-verify, for each model given (default llama3.2-3b).
# Usage: scripts/run_strategy_benchmark.sh [models...]
set -euo pipefail
MODELS=("${@:-llama3.2-3b}")
TIMEOUT=1200
DIRS=()
for MODEL in "${MODELS[@]}"; do
  for STRATEGY in retrieve-then-act act-verify; do
    OUT="results/strategies/${MODEL}-${STRATEGY}-bm25"
    uv run aelab run --model "$MODEL" --strategy "$STRATEGY" --suite warehouse-policy-v1 --retrieval bm25 \
                     --timeout "$TIMEOUT" --out "$OUT"
    DIRS+=("$OUT")
  done
  if [ -f "results/rag/${MODEL}-bm25/results.jsonl" ]; then DIRS+=("results/rag/${MODEL}-bm25"); fi
done
uv run aelab report "${DIRS[@]}" --output results/strategies/README.md
