#!/usr/bin/env bash
# Reproduce the README results on local models (see README, "Local models").
# Usage: scripts/run_benchmark.sh [repeats]
set -euo pipefail
REPEATS="${1:-1}"
TIMEOUT=1200   # seconds per attempt; local CPU/GPU-split inference is slow

uv run aelab validate
uv run aelab run --model qwen3-4b    --repeats "$REPEATS" --timeout "$TIMEOUT" --out results/qwen3-4b
uv run aelab run --model llama3.2-3b --repeats "$REPEATS" --timeout "$TIMEOUT" --out results/llama3.2-3b
uv run aelab run --model llama3.2-3b --strategy cascade --fallback qwen3-4b \
                 --repeats "$REPEATS" --timeout "$TIMEOUT" --out results/cascade-llama-to-qwen
uv run aelab report results/qwen3-4b results/llama3.2-3b results/cascade-llama-to-qwen --output results/README.md
