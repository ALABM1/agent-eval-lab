# Architecture review (v0.2 → v0.3)

This review audits agent-eval-lab as it stood at v0.2, lists the limits that the code and the
measured results actually show, and records the target architecture and the order in which v0.3
addresses them. Decisions are recorded as ADRs in [docs/adr/](adr/).

## 1. Architecture at v0.2

```mermaid
flowchart LR
    subgraph Suites
        S1[warehouse-v1.yaml<br/>22 tasks]
        S2[warehouse-policy-v1.yaml<br/>9 tasks + required passages]
    end
    subgraph Attempt["One attempt (fresh sandbox)"]
        W[Warehouse domain] --> MCP[MCP server<br/>10 tools + search_docs]
        R[Retriever<br/>mode: none / bm25 / hybrid] --> MCP
        AG[Strategy<br/>react / cascade / langgraph] <-->|MCP tool calls| MCP
        AG <--> LLM[OpenAI-compatible model]
    end
    Suites --> Attempt
    AG --> J[(results.jsonl<br/>full trajectories)]
    MCP --> SC[Deterministic scorer<br/>checks, claims, citations]
    J --> SC --> REP[report.py<br/>Wilson CI, Markdown, JSON]
```

What is already sound and is kept:

- **Deterministic scoring, no LLM judge.** Every task has a replayed reference solution and a
  "do nothing fails" check. This is the project's core property; v0.3 keeps it for every new metric.
- **One sandbox per attempt** (fresh state, in-process MCP server), so attempts cannot leak state.
- **Trajectories as data.** `results.jsonl` stores every tool call, argument, result and token
  count, so any number can be recomputed and any failure explained.
- **Typed end to end** (pydantic models, `mypy --strict`) and a test suite that needs no model.

## 2. Limits found

Each item names the evidence. "Measured" means it comes from a run in `results/`.

| # | Limit | Evidence | Impact |
|---|---|---|---|
| L1 | Retrieval is one class with three hard-coded modes. No stage can be swapped or ablated (chunk text, fusion, reranking, query transformation). | `retrieval.py` `Retriever.search` | Cannot answer "which part of retrieval matters". |
| L2 | Retrieval quality is measured only with the task instruction as query, and only recall@k. | `aelab index` | The queries agents actually write (short keywords) and paraphrases are not measured. No precision, MRR or nDCG. |
| L3 | The bottleneck is the agent's decision to search, and no strategy separates retrieval from that decision. | Measured: llama3.2-3b and qwen2.5-7b call `search_docs` in 2 of 9 tasks; a "search first" prompt raises it to 3 of 9 only. | Retrieval improvements cannot show up in task success. |
| L4 | No inference-time check of compliance with retrieved rules. The cascade's self-check verifies claims against the tool log, not against the documents. | Measured: qwen2.5-7b ends 7 of 9 runs with a valid report while the task failed. | Over-confident failures pass every existing gate. |
| L5 | Missing agent and RAG metrics: context precision, whether the answer is grounded in a required passage, tool-selection correctness. | `scoring.py` | Reports cannot separate "found the rule" from "used the rule". |
| L6 | No observability below the attempt level: no spans, no per-call latency of model calls, no trace viewer. `run.json` has no config hash or model digest. | `runner.py` | Hard to debug a slow or failing run, and two runs cannot be proven to use the same model build. |
| L7 | Retries are delegated to the OpenAI SDK and are invisible in results. Tasks run strictly sequentially. | `llm.py`, `runner.run_suite` | Flaky local endpoints silently cost time; hosted APIs are used at a fraction of their throughput. |
| L8 | The embedding cache is rewritten in place. | Measured: `OSError [Errno 22]` on Windows while rewriting `.cache/embeddings/nomic-embed-text.json` during a v0.3 benchmark run. | A half-written cache would poison every later hybrid run. |
| L9 | Small samples: 9 policy tasks, one run each. | Every interval in `results/rag/README.md` overlaps. | No strategy difference is significant yet. Not fixable by code alone. |

## 3. Target architecture (v0.3)

```mermaid
flowchart LR
    Q[query] --> QT[QueryTransformer<br/>identity / LLM rewrite]
    QT --> S1[BM25Source<br/>plain or contextual]
    QT --> S2[DenseSource<br/>plain or contextual]
    S1 --> F[RRF fusion]
    S2 --> F
    F --> RR[Reranker<br/>identity / MMR]
    RR --> H[top-k passages]
    H --> TOOL[search_docs MCP tool]
    H --> RB[retrieval-bench<br/>versioned query set<br/>recall, precision, MRR, nDCG]
    TOOL --> STRAT
    subgraph STRAT[Strategies]
        RE[react]
        RTA[retrieve-then-act<br/>forced first search]
        AV[act-verify<br/>verifier + one retry]
        CA[cascade]
    end
    STRAT --> TR[(traces.jsonl<br/>model / tool / retrieval spans)]
    STRAT --> J[(results.jsonl)]
    J --> SC[Scorer + v0.3 metrics]
```

- **Retrieval pipeline** (`pipeline.py`): typed stages (`CandidateSource`, `Reranker`,
  `QueryTransformer`, RRF fusion) composed from a `PipelineConfig`. The presets `bm25` and
  `hybrid` reproduce the v0.2 modes exactly (tested), so old and new results compare. The
  `Retriever` keeps its v0.2 interface and delegates to a pipeline when one is given (ADR 0001).
- **Retrieval-only benchmark** (`retrieval_eval.py`, `aelab retrieval-bench`): a versioned query
  set with three query styles and binary relevance taken from the suite's required passages (ADR 0002).
- **Strategies** `retrieve-then-act` and `act-verify` plug into the existing `Strategy` protocol and
  are scored by the unchanged scorer. The verifier is part of the agent system at inference time,
  never part of scoring (ADR 0003).
- **Metrics**: context precision, grounded answers, tool-selection correctness, reported with the
  existing over-confidence rate.
- **Observability and robustness**: JSON-lines spans, a trace viewer, an experiment manifest, an
  explicit retry policy and bounded concurrency (ADR 0004, ADR 0005).

## 4. Priorities

| Order | Change | Impact | Effort | Addresses |
|---|---|---|---|---|
| 1 | Composable retrieval pipeline + equivalence tests | High: enables every ablation | Medium | L1 |
| 2 | Retrieval-only benchmark | High: fast, cheap, reproducible signal | Low | L2 |
| 3 | retrieve-then-act and act-verify strategies | High: targets the measured bottleneck | Medium | L3, L4 |
| 4 | v0.3 metrics | Medium | Low | L5 |
| 5 | Atomic cache writes | Medium (data safety) | Low | L8 |
| 6 | Traces, trace viewer, manifest | Medium | Medium | L6 |
| 7 | Retry policy and concurrency | Medium | Low | L7 |
| — | More tasks and repeated runs | High for conclusions | High (authoring + hours of local compute) | L9, left open |

## 5. What v0.3 deliberately does not do

- **No vector database.** The corpus has 73 passages; brute-force cosine over cached vectors takes
  a few milliseconds. A vector store would add a service and a dependency for no measurable gain.
  The `CandidateSource` protocol is where one would plug in when a corpus grows past what fits in memory.
- **No cross-encoder reranker.** It needs PyTorch and a model download that the reference machine
  (4 GB GPU, limited disk) cannot afford; MMR covers redundancy without a new model.
- **No LLM-as-judge metrics** (RAGAS-style faithfulness scored by a model). Every v0.3 metric is
  computed from passage ids, tool logs and final state. Answer faithfulness is approximated by
  citation checks: the report must cite a required passage that the agent was actually shown.
- **No framework rewrite.** LangGraph stays an optional strategy for comparison; the core loop
  stays dependency-light so that its behaviour is fully visible in the trajectory.
