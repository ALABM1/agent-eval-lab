# Changelog

## 0.3.0 (unreleased)

Evaluation-driven agentic RAG. Design notes: [docs/architecture-review.md](docs/architecture-review.md) and [docs/adr/](docs/adr/).

- `pipeline.py`: composable retrieval with typed stages (`CandidateSource`, `Reranker`,
  `QueryTransformer`, RRF fusion): BM25 and dense sources over plain or contextual passage text
  (title and section prefixed), MMR reranking, LLM query rewriting. Presets `bm25` and `hybrid`
  reproduce the 0.2 modes exactly. `aelab run --pipeline <preset>`.
- `aelab retrieval-bench` and `retrieval_eval.py`: retrieval scored alone on the versioned query set
  `evalsets/warehouse-docs-queries-v1.yaml` (27 queries, three styles): recall, precision, hit rate,
  MRR and nDCG at k.
- Hosted-model benchmark: `scripts/run_hosted_benchmark.sh`, four hosted models in `configs/models.yaml`
  (NVIDIA NIM and Groq, keys read from `NVIDIA_API_KEY` and `GROQ_API_KEY`), results in `results/hosted/`
  and a README figure. Groq runs are limited by its free-tier rate limit.
- Retry: the delay now honours the server's `Retry-After` header or "try again in Ns" message, capped at
  90 s, after Groq's token-per-minute limit exposed retries that returned too early. 7 new tests (209 total).
- Strategies `retrieve-then-act` (forced first search) and `act-verify` (verifier model plus one
  corrected retry), on the existing `Strategy` protocol and the unchanged scorer.
- Metrics: context precision, grounded answers, tool-selection correctness; verifier tokens counted
  as `overhead_usage`. New "Tool use" table in reports.
- Observability: `traces.jsonl` with model, tool, retrieval and retry spans; `aelab trace`; `run.json`
  gains a config hash, the concurrency setting and Ollama model digests.
- Robustness: explicit retry policy (exponential backoff, full jitter, transient errors only) in
  place of the SDK's hidden retries; `aelab run --concurrency n`; atomic, retried embedding-cache writes.
- Results written by 0.1 and 0.2 still load and render (new fields have defaults).

## 0.2.0 (2026-11-30)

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
