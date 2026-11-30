# Changelog

## 0.2.0 (unreleased)

Retrieval-augmented tasks.

- `warehouse-docs` corpus: 20 Markdown documents (supplier contracts, shipping, cancellation and
  returns policies, customer notes, product sheets) split into 73 passages with stable ids,
  including superseded and ended documents as distractors.
- `retrieval.py`: Markdown chunking, pure-Python BM25, embeddings through any OpenAI-compatible
  `/v1/embeddings` endpoint, Reciprocal Rank Fusion, on-disk embedding cache, and a deterministic
  hashing embedder for tests.
- `search_docs` MCP tool (read-only), exposed only when retrieval is enabled, so `warehouse-v1`
  runs see the same 10 tools as before.
- `warehouse-policy-v1` suite: 9 tasks whose correct action depends on a documented rule, each
  with `required_passages`. New check type `purchase_max_qty`.
- Reports gain an optional `sources` field. New metrics: docs-search rate, evidence recall,
  citation rate, unsupported and unknown citations. The cascade self-check rejects citations the
  agent was never shown.
- CLI: `aelab run --retrieval none|bm25|hybrid`, `aelab index` (index check and retrieval-only
  recall@k), `aelab serve --retrieval bm25`. `embedding:` section in `configs/models.yaml`.
- `scripts/run_rag_benchmark.sh` compares the three modes. Results from 0.1.0 still load and render.

## 0.1.0 (2026-11-29)

First release.

- Warehouse MCP server: 10 typed tools with MCP annotations, actionable business errors, stdio mode.
- `warehouse-v1` suite: 22 tasks over 6 categories, with deterministic checks and reference solutions.
- Native ReAct agent for any OpenAI-compatible endpoint, LangGraph strategy, and a cascade
  strategy gated by an inference-time claim check.
- Claim verification: structured end-of-task reports checked against the tool log.
- Reports with Wilson 95% intervals, per-category success and failure details.
- CLI `aelab` (`tasks`, `validate`, `doctor`, `run`, `report`, `serve`), CI, Docker image.
