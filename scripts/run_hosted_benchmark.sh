#!/usr/bin/env bash
# Hosted-model benchmark: the same suites and strategies as the local runs, on OpenAI-compatible APIs.
#   1. warehouse-v1 (22 tasks), react, one run per task
#   2. warehouse-policy-v1 (9 document tasks), react and retrieve-then-act with BM25, REPEATS runs per task
# Keys come from the environment (GROQ_API_KEY, NVIDIA_API_KEY), never from a file.
# Usage: scripts/run_hosted_benchmark.sh [models...]   (default: the four hosted models of configs/models.yaml)
set -uo pipefail
MODELS=("$@")
if [ ${#MODELS[@]} -eq 0 ]; then
  MODELS=(groq-gpt-oss-20b nim-nemotron-bolt-4b groq-gpt-oss-120b nim-nemotron-lightning-30b)
fi
REPEATS="${REPEATS:-3}"
CONCURRENCY="${CONCURRENCY:-2}"
TIMEOUT=300
DIRS=()
for MODEL in "${MODELS[@]}"; do
  OUT="results/hosted/${MODEL}-react"
  uv run aelab run --model "$MODEL" --suite warehouse-v1 --timeout "$TIMEOUT" --concurrency "$CONCURRENCY" --out "$OUT" && DIRS+=("$OUT")
  for STRATEGY in react retrieve-then-act; do
    OUT="results/hosted/${MODEL}-policy-${STRATEGY}-bm25"
    uv run aelab run --model "$MODEL" --strategy "$STRATEGY" --suite warehouse-policy-v1 --retrieval bm25 \
                     --repeats "$REPEATS" --timeout "$TIMEOUT" --concurrency "$CONCURRENCY" --out "$OUT" && DIRS+=("$OUT")
  done
done
if [ ${#DIRS[@]} -gt 0 ]; then
  uv run aelab report "${DIRS[@]}" --output results/hosted/README.md
fi
