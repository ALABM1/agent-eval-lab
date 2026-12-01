# ADR 0001: Composable retrieval pipeline with presets that reproduce v0.2

Status: accepted (v0.3)

## Context
v0.2 retrieval was one class with three hard-coded modes (`none`, `bm25`, `hybrid`). The
measured question for v0.3 is which retrieval choices matter (indexing text, sparse vs dense,
fusion, reranking, query rewriting), and that requires changing one stage at a time.

## Decision
Split retrieval into typed stages in `pipeline.py`: `CandidateSource` (BM25 or dense, over the
passage body or the body with its title and section), RRF fusion over every query variant and
source, a `Reranker` (identity or MMR) and a `QueryTransformer` (identity or LLM rewriting). A
`PipelineConfig` names a combination; presets cover the ablations. The `Retriever` keeps its v0.2
interface and delegates to a pipeline when given one, and runs are labelled with the pipeline name.

## Consequences
- The presets `bm25` and `hybrid` return exactly the v0.2 rankings (tests compare them on every
  policy task), so v0.2 and v0.3 results stay comparable.
- New stages are added by implementing a protocol, without touching the MCP tool or the scorer.
- Cost: two code paths exist until the v0.2 modes are retired. Kept on purpose for backward compatibility.
