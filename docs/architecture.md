# Architecture

agent-eval-lab measures how reliably a tool-calling agent completes multi-step business tasks,
and whether what it *reports* matches what it *did*. It is built so that every number is
reproducible and every failure is explainable from a saved trajectory.

```mermaid
flowchart LR
    subgraph Suite["Task suite (YAML)"]
        T[instruction + seed + checks + gold]
    end
    subgraph Run["One attempt (isolated)"]
        S[Seeded warehouse state] --> M[MCP server<br/>10 typed tools]
        A[Agent strategy<br/>ReAct / LangGraph / Cascade] <-->|tool calls over MCP| M
        L[LLM endpoint<br/>OpenAI-compatible] <--> A
    end
    T --> S
    A -->|trajectory| J[(results.jsonl)]
    M -->|final state| SC[Scorer]
    J --> SC
    SC --> R[Report<br/>Markdown / JSON]
```

## Components

| Module | Responsibility |
|---|---|
| `domain.py` | Warehouse business rules: atomic multi-line orders, no negative stock, cancellation and shipping rules, purchase budget. Pure Python, no I/O. |
| `fixtures.py` | Default catalog and per-task seed patches (stock overrides, budget, historical orders). |
| `retrieval.py` | Corpus loading and Markdown chunking with stable passage ids, BM25, embeddings (OpenAI-compatible endpoint, or a deterministic hashing embedder for tests), Reciprocal Rank Fusion, on-disk embedding cache, and parsing of retrieved ids from the tool log. |
| `corpora/` | Built-in document corpora (`warehouse-docs`: 20 Markdown files). |
| `mcp_server.py` | Exposes the domain as 10 MCP tools (plus `search_docs` when retrieval is enabled) with typed inputs and MCP annotations (read-only, destructive). Business errors become `ToolError`s with actionable messages. Runs in-process for evaluation or over stdio (`aelab serve`). |
| `tasks.py` | Task and suite schemas, 10 deterministic check types, suite loading, reference-solution replay. |
| `toolsession.py` | Bridges an MCP client session to OpenAI-style tool definitions. Inlines `$ref` schemas so small models see flat JSON Schema. |
| `llm.py` | `ChatModel` protocol. `OpenAICompatibleModel` (timeouts, retries, token usage) and `ScriptedModel` for offline tests. |
| `agents.py` | `ReActAgent` (native loop) and `langgraph_attempt` (LangGraph prebuilt ReAct agent on the same tools). |
| `claims.py` | The structured end-of-task report, and verification of each claim against the tool log. |
| `scoring.py` | Per-run metrics, and the inference-time `self_check` used by the cascade. |
| `runner.py` | Environments, strategies (single, cascade, LangGraph), deadlines, JSONL persistence. |
| `report.py` | Aggregation with Wilson 95% intervals, Markdown and JSON output. |
| `cli.py` | `aelab` command line. |

## Retrieval (v0.2)

```mermaid
flowchart LR
    D[(corpora/warehouse-docs<br/>20 Markdown files)] --> C[Chunker<br/>one passage per section<br/>id = doc#n]
    C --> B[BM25 index]
    C --> E[Embedder<br/>/v1/embeddings]
    E <--> K[(.cache/embeddings)]
    Q[search_docs query] --> B
    Q --> E
    B -->|top 20| F[RRF fusion<br/>1 / (60 + rank)]
    E -->|top 20 by cosine| F
    F -->|top k passages + ids| A[Agent]
    A -->|report.sources| S[Scorer]
    A -->|tool log| S
    T[task.required_passages] --> S
    S --> M[evidence recall<br/>citation faithfulness]
```

In `bm25` mode the fusion step is skipped. In `none` mode the `search_docs` tool is not
registered at all, so the agent cannot even try. The retriever is read-only and shared by all
sandboxes of a run; `prepare()` embeds the corpus once, before the first task starts its clock.

## Retrieval pipeline and strategies (v0.3)

```mermaid
flowchart LR
    Q[query] --> QT[QueryTransformer<br/>identity or LLM rewrite]
    QT --> SP[BM25Source<br/>plain or contextual]
    QT --> DE[DenseSource<br/>plain or contextual]
    SP --> F[RRF over every<br/>variant x source]
    DE --> F
    F --> RR[Reranker<br/>identity or MMR]
    RR --> K[top k]
    K --> T[search_docs tool]
    K --> B[aelab retrieval-bench]
```

| Module | Responsibility |
|---|---|
| `pipeline.py` | Typed retrieval stages, `PipelineConfig` and presets, `build_pipeline`. The `Retriever` delegates to a pipeline when given one. |
| `retrieval_eval.py` | Versioned query sets, recall, precision, hit rate, MRR and nDCG at k, Markdown and JSON. |
| `evalsets/` | `warehouse-docs-queries-v1.yaml`. |
| `agents.py` | Adds `RetrieveThenActAgent` and the verifier (`verify_attempt`). |
| `runner.py` | Adds `ActVerify`, bounded concurrency, the config hash and tracing per task. |
| `tracing.py` | JSON-lines spans through context variables; `aelab trace`. |
| `retry.py` | Backoff with full jitter on transient errors. |

Strategy flow for `act-verify`:

```mermaid
sequenceDiagram
    participant A as Actor (ReAct)
    participant E1 as Sandbox 1
    participant V as Verifier model
    participant E2 as Sandbox 2
    A->>E1: tool calls, report
    V->>E1: search_docs(instruction) (not scored)
    V-->>V: compliant? critique
    alt compliant and self-check passes
        E1-->>A: scored as is
    else objection
        A->>E2: retry with the critique appended
        E2-->>A: scored
    end
```

The reasons, trade-offs and rejected options are in [architecture-review.md](architecture-review.md)
and the ADRs in [adr/](adr/).

## Design decisions

**Deterministic scoring, no LLM judge.** Success is a set of assertions on the final state and
the final answer (`stock`, `order_has_line`, `purchase_qty`, `no_state_change`, ...). A judge
model would add cost, variance and its own failure modes. Every task also ships a reference
solution; CI replays it to prove the task is solvable, and checks that "doing nothing" fails, so
no check can pass vacuously.

**One isolated environment per attempt.** Each attempt gets a fresh seeded state and its own MCP
server instance in the same process. No shared state, no ordering effects between tasks, and the
scorer can read the final state directly.

**Claims are verified from the trajectory alone.** The agent ends with `submit_report`, listing
one structured claim per state change. A claim is supported only if a distinct successful tool
call produced it. Because this needs no ground truth, the same check can run in production as a
guardrail, and here drives the cascade.

**Cascade routing.** A small model tries first. If its self-check fails (no valid report, an
unsupported claim, or a state change it did not report), the sandbox is discarded and a larger
model retries from scratch. This assumes changes can be thrown away (dry-run or staging). The
report shows the escalation rate next to success and tokens, so the trade-off is visible.

**Failure is data, not an exception.** Malformed JSON arguments, unknown tools and business
errors are returned to the agent as tool errors and counted. Timeouts and crashes keep the
partial trajectory. A broken task never stops a run.

**Policies are checked, not enforced.** In the retrieval suite the domain accepts a purchase
order that breaks a supplier contract, and the task's checks reject the final state. Enforcing
the rule in the domain would turn it into a tool error, and the agent could learn the rule from
the error message without retrieving anything, which would make retrieval impossible to measure.

**Citations are verified like claims.** The report's `sources` are matched against the passage
ids that `search_docs` returned in the same run. No ground truth is needed, so the check runs at
inference time too (it gates the cascade).

**Provider-agnostic.** Any OpenAI-compatible endpoint works. API keys are read from environment
variables named in `configs/models.yaml` and are never written to results.

## Adding a domain

1. Write the business logic as a plain class with explicit errors (see `domain.py`).
2. Expose it with an `MCPServer` (see `mcp_server.py`), mapping business errors to `ToolError`.
3. Add check types for its state, and a YAML suite with reference solutions.
4. `aelab validate --suite your-suite.yaml` must pass before any model is evaluated.
