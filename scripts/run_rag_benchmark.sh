#!/usr/bin/env bash
# Retrieval benchmark: the same agent on warehouse-policy-v1 without documents, with BM25 and
# with hybrid search (BM25 + nomic-embed-text, fused with RRF).
# Prerequisite for hybrid: ollama pull nomic-embed-text
# Usage: scripts/run_rag_benchmark.sh [repeats] [models...]   (default: 1 repeat, qwen3-4b)
set -euo pipefail
REPEATS="${1:-1}"
shift || true
MODELS=("${@:-qwen3-4b}")
[ ${#MODELS[@]} -eq 0 ] && MODELS=(qwen3-4b)
TIMEOUT=1200   # seconds per attempt; local CPU/GPU-split inference is slow

uv run aelab validate --suite warehouse-policy-v1
uv run aelab index --suite warehouse-policy-v1 --retrieval bm25
uv run aelab index --suite warehouse-policy-v1 --retrieval hybrid   # also embeds the corpus once (cached)

DIRS=()
for MODEL in "${MODELS[@]}"; do
  for MODE in none bm25 hybrid; do
    OUT="results/rag/${MODEL}-${MODE}"
    uv run aelab run --model "$MODEL" --suite warehouse-policy-v1 --retrieval "$MODE" \
                     --repeats "$REPEATS" --timeout "$TIMEOUT" --out "$OUT"
    DIRS+=("$OUT")
  done
done
uv run aelab report "${DIRS[@]}" --output results/rag/README.md
