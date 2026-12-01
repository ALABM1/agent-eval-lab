# ADR 0002: Retrieval-only benchmark on a versioned query set, without a judge

Status: accepted (v0.3)

## Context
Agent runs take minutes per task on local models and mix retrieval quality with the agent's
decisions. Retrieval needs its own fast, repeatable measurement.

## Decision
`aelab retrieval-bench` scores pipeline presets on `evalsets/warehouse-docs-queries-v1.yaml`:
27 queries, three per policy task in three styles (the task instruction, a short keyword query of
the kind agents write, a paraphrase that avoids the passage's words). Relevance is binary and
taken from the task's `required_passages`, so no judge and no extra labelling is needed. Metrics:
recall@k (context recall), precision@k (context precision), hit@k, MRR, nDCG@k, recall per style.
The set is versioned; queries were written before any configuration was run and are not tuned.

## Consequences
- Seconds per configuration instead of hours, and identical inputs across runs.
- Binary relevance from required passages undercounts passages that are useful but not required,
  which depresses precision@k for every configuration alike (at most 1 or 2 relevant ids per query).
- 27 queries is small: differences of a few points are within noise and are reported as such.
