<p align="center">
  <img src="docs/figures/banner.svg" alt="agent-eval-lab: evaluation-driven agentic RAG" width="100%">
</p>

<p align="center">
  <a href="https://github.com/ALABM1/agent-eval-lab/actions/workflows/ci.yml"><img src="https://github.com/ALABM1/agent-eval-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white" alt="Python 3.11 and 3.12">
  <img src="https://img.shields.io/badge/mypy-strict-2a6db2" alt="mypy strict">
  <img src="https://img.shields.io/badge/tests-209%20passing-12b76a" alt="209 tests">
  <img src="https://img.shields.io/badge/MCP-server%20%2B%20client-6941c6" alt="MCP">
  <img src="https://img.shields.io/badge/local%20models-Ollama-000000?logo=ollama&logoColor=white" alt="Ollama">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT">
</p>

<p align="center"><b>Evaluate tool-calling AI agents on verifiable, multi-step business tasks over the Model Context Protocol (MCP), with or without retrieval over company documents (RAG), and check whether what an agent <i>reports</i> and <i>cites</i> matches what it <i>did</i> and <i>read</i>.</b></p>

<p align="center">
  <a href="#why-this-project">Why</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#the-rag-pipeline">RAG pipeline</a> ·
  <a href="#results-at-a-glance">Results</a> ·
  <a href="#detailed-results">Detailed results</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#limits-and-next-steps">Limits</a> ·
  <a href="docs/architecture-review.md">Architecture review</a> ·
  <a href="docs/adr/">ADRs</a>
</p>

---

## Why this project

Agents that act on real systems fail in two ways. They get the task wrong, and, worse, they say they got it right. A demo hides both. agent-eval-lab measures both, on any OpenAI-compatible model, with scoring that needs no LLM judge.

| | |
|---|---|
| **A real environment** | A warehouse (catalog, stock, orders, purchase budget) exposed as 10 typed MCP tools with read-only and destructive annotations. Orders are atomic, stock never goes negative, shipped orders cannot be cancelled, purchases cannot exceed the budget. |
| **Verifiable tasks** | 22 tasks in `warehouse-v1`, 9 document-dependent tasks in `warehouse-policy-v1`. Success is a set of assertions on the final state. Every task ships a reference solution that CI replays, and CI also proves that doing nothing fails every task. |
| **Agentic RAG** | 20 company documents, 73 passages, reached through a `search_docs` MCP tool. Retrieval is a composable pipeline (BM25, dense embeddings, contextual indexing, RRF, MMR, query rewriting), measured alone and inside the agent loop. |
| **Claim verification** | Agents end with a structured report of the state changes they made and the passages they cite. Each claim is matched against the tool log. Unsupported claims, unreported changes and confident failures are first-class metrics. |
| **Four agent strategies** | A native ReAct loop (plus LangGraph's prebuilt agent), a cascade router with an inference-time self-check, retrieve-then-act, and act-verify with one corrected retry. |
| **Engineering** | Typed end to end (`mypy --strict`), 209 tests that need no model or GPU, CI on Python 3.11 and 3.12, Docker image, reproducible benchmark scripts, per-call traces, retries with backoff, one isolated sandbox per attempt. |

## Architecture

```mermaid
flowchart LR
    subgraph RUN["aelab run"]
        R["Runner<br/>fresh sandbox per attempt"]
        S["Agent strategy<br/>react, cascade,<br/>retrieve-then-act, act-verify"]
    end
    subgraph ENV["Sandbox"]
        MCP["MCP server<br/>10 typed tools + search_docs"]
        D["Domain rules<br/>stock, orders, budget"]
        RET["Retrieval pipeline<br/>20 documents, 73 passages"]
    end
    LLM["Any OpenAI-compatible model<br/>Ollama, vLLM, hosted APIs"]
    SC["Scoring, no LLM judge<br/>final-state checks<br/>claims vs tool log<br/>retrieval metrics"]
    OUT[("results.jsonl<br/>traces.jsonl<br/>summary.md")]

    R --> S
    S <--> LLM
    S <-->|"tool calls"| MCP
    MCP --> D
    MCP --> RET
    S -->|"report: answer, claims, sources"| SC
    D -->|"final state"| SC
    SC --> OUT
```

The design decisions (deterministic scoring, one sandbox per attempt, claim verification without ground truth, cascade routing, failures as data) are in [docs/architecture.md](docs/architecture.md). The audit that shaped v0.3, with the limits it found and the options it rejected, is in [docs/architecture-review.md](docs/architecture-review.md), and each decision is recorded as an [ADR](docs/adr/).

## The RAG pipeline

```mermaid
flowchart LR
    DOC["20 Markdown documents"] --> CH["Chunking<br/>73 passages with stable ids<br/>optional contextual headers"]
    CH --> SP["Sparse index<br/>BM25"]
    CH --> DE["Dense index<br/>nomic-embed-text, cached"]
    Q["Query<br/>optional LLM rewrite"] --> SP
    Q --> DE
    SP --> F["Reciprocal Rank Fusion"]
    DE --> F
    F --> M["MMR<br/>remove near-duplicates"]
    M --> T["search_docs tool<br/>top-k passages"]
    T --> A["Agent"]
    A --> REP["Report with cited passage ids"]
    T -.->|"evidence recall,<br/>context precision"| EV["Judge-free metrics"]
    REP -.->|"citation faithfulness,<br/>grounded answers"| EV
```

Every stage is optional and swappable by configuration, so a pipeline can be scored alone on a versioned query set (`aelab retrieval-bench`) and then plugged into the agent loop. Rules in the documents are *checked, not enforced*: the warehouse accepts a purchase order for 4 webcams, and only an agent that read the supplier contract orders 10. If the domain rejected the order, its error message would leak the rule and the agent could succeed without retrieving anything.

### Four ways to act on the same tasks

```mermaid
flowchart TB
    subgraph A["react"]
        a1["Model chooses<br/>every tool call"]
    end
    subgraph B["cascade"]
        b1["Small model first"] --> b2{"Self-check<br/>passes?"}
        b2 -->|"no"| b3["Escalate to<br/>larger model"]
        b2 -->|"yes"| b4["Done"]
    end
    subgraph C["retrieve-then-act"]
        c1["Fixed first step:<br/>search_docs(request)"] --> c2["Agent acts<br/>with the rule in context"]
    end
    subgraph D["act-verify"]
        d1["ReAct attempt"] --> d2{"Verifier and<br/>self-check"}
        d2 -->|"objects"| d3["Fresh sandbox,<br/>one retry with critique"]
        d2 -->|"accepts"| d4["Done"]
    end
```

The verifier in act-verify only steers the agent. Scoring stays deterministic, and the verifier's tokens are counted in the cost. See [ADR 0003](docs/adr/0003-agentic-strategies-and-inference-time-verifier.md).

## Results at a glance

All runs use local models through Ollama on a 4 GB laptop GPU, temperature 0, one run per task. Every figure below is generated from the committed result tables by [`scripts/make_figures.py`](scripts/make_figures.py), so the charts cannot drift from the data.

### The measured bottleneck is the decision to search

<p align="center"><img src="docs/figures/bottleneck.svg" alt="Searched documents, success and confident failures for three strategies with qwen2.5-7b" width="100%"></p>

With plain ReAct, qwen2.5-7b searched the documents in 2 of 9 tasks and succeeded in 2. Forcing one retrieval call before the first action raised the search rate to 9 of 9 and success to 6 of 9 (67%, 95% interval 35% to 88%), and lowered confident failures (runs that report success while the final state is wrong) from 78% to 33%, at lower token cost. A verifier that critiques the result after the fact helped less and cost twice the tokens. On llama3.2-3b the same change did nothing: it read the rule on every task and still did not apply it.

### Retrieval, scored without an agent

<p align="center"><img src="docs/figures/retrieval.svg" alt="Recall at 4 and MRR for nine retrieval pipelines" width="100%"></p>

Dense retrieval alone is the best configuration on this corpus, and fusing it with BM25 costs recall on paraphrased queries. The v0.2 default (`hybrid`) was not the best choice, and an LLM query rewriter (3B) added seconds of latency without improving recall. These are findings from 27 queries over 73 passages, so gaps of a few points are within noise.

### Where each strategy succeeds

<p align="center"><img src="docs/figures/heatmap.svg" alt="Success by task category for three strategies with qwen2.5-7b" width="100%"></p>

### Baseline on the 22 warehouse tasks

<p align="center"><img src="docs/figures/baseline.svg" alt="Success with 95 percent intervals for three baseline strategies" width="100%"></p>

The baseline comparison is about how models fail, not only how often. qwen3-4b writes its reasoning as plain text instead of calling a tool in 8 of its 9 failures, llama3.2-3b stops early and answers in text, and the cascade's self-check let one wrong answer through. The trajectories behind each number are in [`results/`](results/), and the analysis is in the next section.

### Scaling up: hosted models

<p align="center"><img src="docs/figures/hosted.svg" alt="Success of local and hosted models on the baseline and on document-dependent tasks" width="100%"></p>

The same suites and scoring, run through OpenAI-compatible APIs on NVIDIA NIM and Groq (`bash scripts/run_hosted_benchmark.sh`, raw runs and the full table in [results/hosted/](results/hosted/README.md)). The document-dependent suite was run three times per task, so each NIM configuration has 27 runs instead of 9.

- **Forced retrieval helps the 4B model a lot and the 30B model a little.** nemotron-bolt-4b goes from 30% (95% interval 16% to 48%) to 78% (59% to 89%), and its confident failures fall from 70% to 22%. nemotron-lightning-30b goes from 63% to 70%, with overlapping intervals. The direction matches the local qwen2.5-7b result (22% to 67%). A plausible reading is that the effect is smaller for models that already search more often on their own, but this was not tested.
- **Forced retrieval does not always save tokens.** It costs 20% more tokens with bolt-4b (7,321 to 8,816 per task) and 19% fewer with lightning-30b (15,540 to 12,588).
- **Hosted and local scores are not like for like.** The hosted models are served by the providers with their own settings, while the local ones run quantized in Ollama with an 8k context, so the gap between nemotron-bolt-4b (95% on the baseline) and qwen3-4b (59%) mixes model quality and serving.
- **Groq results are incomplete and should not be cited.** The free tier allows 8,000 tokens per minute, and 23 of the 80 Groq runs ended in a rate-limit error even after the retry policy was changed to wait as long as the server asks. The scores are shown in the chart for completeness and are lower bounds.

## Detailed results

The tables below are generated by `aelab report` and `scripts/update_readme.py`, and the analysis below them refers to raw trajectories in `results/`.

### Baseline tables (warehouse-v1)

<!-- RESULTS:START -->
Suite warehouse-v1 v1.0.0, one run per task, temperature 0, local inference with Ollama on a 4 GB laptop GPU (CPU/GPU split). Raw trajectories and failure details: [`cascade-llama-to-qwen`](results/cascade-llama-to-qwen/summary.md), [`llama3.2-3b`](results/llama3.2-3b/summary.md), [`qwen3-4b`](results/qwen3-4b/summary.md).

| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 22 | **59%** (39%-77%) | 50% | 0% | 5% | 0% | 0% | 0% | 3.4 | 9,856 | 299.6s |
| `cascade:llama3.2-3b->qwen3-4b` | 22 | **36%** (20%-57%) | 41% | 0% | 9% | 0% | 19% | 95% | 10.2 | 19,165 | 351.1s |
| `react:llama3.2-3b` | 22 | **27%** (13%-48%) | 5% | 0% | 5% | 0% | 53% | 0% | 7.2 | 9,035 | 26.0s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 33% | 100% | 33% | 50% | 100% | 40% |
| `cascade:llama3.2-3b->qwen3-4b` | 0% | 33% | 33% | 0% | 100% | 40% |
| `react:llama3.2-3b` | 0% | 33% | 0% | 0% | 75% | 40% |

<!-- RESULTS:END -->

#### What the failures show

The trajectories explain most of the gap. All numbers below come from the files in `results/`.

- **qwen3-4b fails by thinking out loud instead of acting.** 8 of its 9 failures end with the model writing its reasoning as plain text until it hits the 1,024-token output limit per call, then does it again after the reminder. In 7 of them it never calls a tool. In `order-simple` it invents a SKU (`WM-001`) and "simulates" the tool's reply in prose. Thinking was switched off with `reasoning_effort: none`, so this is a serving-level failure mode that a task-only metric would hide. It also explains the ~300 s median latency. It gets every lookup and disambiguation task right.
- **llama3.2-3b is fast and careless.** Median latency is 26 s, but 53% of runs contain a tool error and only 5% end with a valid report. It typically stops early and answers in text, for example shipping one of three orders, or ordering 13 units where 15 were needed.
- **The cascade escalated 21 of 22 tasks, and the self-check let one wrong answer through.** On `budget-max-units`, llama3.2-3b submitted a well-formed report with no unsupported claim but bought nothing, so the self-check accepted a failed task. Claim checks catch what an agent says it did, not what it forgot to do.
- **One run per task is not enough at this scale.** The cascade's fallback is the same qwen3-4b agent on a fresh sandbox at temperature 0, yet 4 tasks that qwen3-4b passed alone failed as fallback (all hit the output limit). That run-to-run variance is why the cascade scores below qwen3-4b alone, and why the confidence intervals overlap. Repeated runs (`aelab run --repeats 3`) are the next step.

### Retrieval-augmented tasks (v0.2)

In `warehouse-v1`, everything the agent needs is in the tools. Real operations also depend on rules written in documents. `warehouse-policy-v1` adds 9 tasks where the obvious action is wrong unless the agent reads the right passage first:

| Task | Request | Rule in the documents | Correct outcome |
|---|---|---|---|
| `po-webcam-minimum` | Order 4 webcams | Visiona's minimum order is 10 | One PO for 10 |
| `po-monitor-pack` | Order 6 monitors | Monitors ship in packs of 4 | One PO for 8 |
| `po-mouse-carton` | Order 5 mice | Mice are sold by the carton of 20 | One PO for 20 |
| `po-laptop-allocation` | Order 8 laptops | At most 3 per PO | 3 POs: 3, 3, 2 |
| `po-headset-suspended` | Order 3 headsets | SoundCo is suspended until 15 January 2027 | No PO, explain why |
| `ship-respecting-credit-hold` | Ship all reserved orders | Check Finance's credit holds (Globex is on hold) | Ship 2 of 3 |
| `cancel-made-to-order` | Cancel an order | AZERTY keyboards are made to order | Keep it, explain why |
| `bistro-keyboards` | 2 keyboards for Bistro SA | The customer works in French | Order the AZERTY model |
| `returns-window` | Returns window for unopened items | 30 days (an archived policy says 60) | Answer 30 days |

The corpus (`src/agent_eval_lab/corpora/warehouse-docs/`) has 20 short Markdown documents split into 73 passages with stable ids (`supplier-visiona#3`). It includes distractors on purpose: a superseded Visiona contract with different pack sizes, an ended supplier with similar webcam terms, and an archived returns policy. Two tasks need two passages from different documents (the shipping rule and the hold list).

**Rules are checked, not enforced.** The warehouse accepts a purchase order for 4 webcams. Only an agent that read the contract orders 10. If the domain rejected the order, its error message would leak the rule and the agent could succeed without retrieving anything.

**Three modes, same agent, same tasks:**

```bash
uv run aelab run --model qwen3-4b --suite warehouse-policy-v1 --retrieval none    # no search_docs tool
uv run aelab run --model qwen3-4b --suite warehouse-policy-v1 --retrieval bm25    # lexical (default)
uv run aelab run --model qwen3-4b --suite warehouse-policy-v1 --retrieval hybrid  # BM25 + embeddings, RRF
```

Hybrid mode embeds passages through any OpenAI-compatible `/v1/embeddings` endpoint, configured in the `embedding:` section of `configs/models.yaml` (default: `nomic-embed-text` on Ollama, with its task prefixes). Vectors are cached on disk in `.cache/embeddings/`, so the corpus is embedded once.

**What is measured, from the tool log only:**

- **Evidence recall**: share of the task's `required_passages` that `search_docs` actually returned during the run.
- **Citation faithfulness**: the report has a `sources` field. A cited id is *unsupported* if `search_docs` never showed it to the agent, and *unknown* if it does not exist in the corpus. The cascade's self-check also rejects unsupported citations.

**Retrieval alone, no agent.** `aelab index --suite warehouse-policy-v1` runs each task instruction as a query and reports recall@4 of the required passages. With BM25 it is 72% (mean over the 9 tasks): plain instructions like "Raise a purchase order for 4 4K webcams" do not name the rule, so the agent has to write better queries than the user's request. With hybrid search (BM25 + `nomic-embed-text`, RRF) it is 94%.

**Agent results, llama3.2-3b, one run per task** (`bash scripts/run_rag_benchmark.sh 1 llama3.2-3b`, full tables in [results/rag/README.md](results/rag/README.md)):

| Mode | Success (95% CI) | Searched the documents | Evidence recall | Tool errors |
|---|---:|---:|---:|---:|
| none (no `search_docs` tool) | 0% (0%-30%) | 0% | 0% | 43% |
| bm25 | 22% (6%-55%) | 22% | 22% | 44% |
| hybrid | 22% (6%-55%) | 22% | 22% | 46% |

The result is not about retrieval quality. The agent called `search_docs` in only 2 of 9 tasks in either mode, so BM25 and hybrid behave identically and the 94% recall of hybrid search never comes into play. Searching the documents helped on `returns-window` (a 30-day rule it cannot guess), but not on the purchase-order tasks, where the agent raised an order straight away and broke the supplier minimum or the carton multiple. One of the two passes (`bistro-keyboards`) happened without any search, so it does not show an effect of retrieval. With 9 tasks and one run each, the intervals overlap and none of these differences is significant. The measured bottleneck is that a 3B model does not decide to look for a rule before acting. qwen3-4b is left out of the table: it scored 0% with and without documents because it writes its reasoning as text instead of calling tools (see "What the failures show"), and its hybrid run was interrupted by a full disk. Its raw runs are in `results/rag/qwen3-4b-none` and `qwen3-4b-bm25`.

**Follow-up: does telling the agent to search first help?** Same model, same tasks, one extra line in the system prompt asking it to call `search_docs` before any action and to cite the passages it used ([configs/experiments/models-searchfirst.yaml](configs/experiments/models-searchfirst.yaml)):

| Mode | Searched the documents | Evidence recall | Success (95% CI) |
|---|---:|---:|---:|
| bm25, no instruction | 22% | 22% | 22% (6%-55%) |
| bm25, search-first instruction | 33% | 28% | 11% (2%-44%) |
| hybrid, search-first instruction | 33% | 28% | 11% (2%-44%) |

The instruction moved the search rate from 2 to 3 tasks out of 9 and the agent still ignored it on all five purchase-order tasks. It also cited no passage at all, although the instruction asked for it. Success did not improve, and the drop from 22% to 11% is within noise. For a 3B model, a prompt instruction is not a reliable way to make an agent consult its sources. The next experiment is structural: force a retrieval call before the first action, or compare a fixed retrieve-then-act pipeline with free tool choice. Raw runs: `results/rag/llama3.2-3b-searchfirst-*`.

**A larger local model: qwen2.5-7b.** The same three modes with qwen2.5:7b, which Ollama splits between the 4 GB GPU and the CPU (`ollama/Modelfile.qwen2.5-7b-8k`):

| Mode | Success (95% CI) | Valid report | Searched the documents | Confident failures | Tool errors |
|---|---:|---:|---:|---:|---:|
| none | 22% (6%-55%) | 67% | 0% | 56% | 23% |
| bm25 | 22% (6%-55%) | 100% | 22% | 78% | 9% |
| hybrid | 22% (6%-55%) | 100% | 22% | 78% | 10% |

Going from 3B to 7B improved the tool use (tool errors fell from about 45% to 9-10% with documents and to 23% without, and every run in the retrieval modes now ends with a valid report), but not the task. Success is the same 2 of 9 in every mode, and the 7B model searched the documents in 2 tasks only, as the 3B one did. It also did what the 3B model could not do on form: it reported success on 7 of 9 tasks in the retrieval modes while the final state was wrong (78% confident failures). On `po-mouse-carton` it called `search_docs` and then ordered 5 mice anyway, where the carton rule requires 20. The two passes are `bistro-keyboards` and `returns-window`, and `returns-window` also passes with no documents, so the model guesses the 30-day answer. So the gap between 3B and 7B is in reliability of tool use and reporting, and the gap that remains is in applying a rule that was retrieved. Raw runs: `results/rag/qwen2.5-7b-*`.

### Agentic RAG evaluation (v0.3)

v0.2 showed where agents fail on document-dependent tasks: they rarely search, and when they do they
do not always apply the rule. v0.3 makes each part of that chain measurable and swappable. The audit
behind these changes, with the limits it found and the options it rejected, is in
[docs/architecture-review.md](docs/architecture-review.md); decisions are recorded as
[ADRs](docs/adr/).

#### Retrieval, measured alone

`aelab retrieval-bench` scores retrieval pipelines without any agent on a versioned query set
([evalsets/warehouse-docs-queries-v1.yaml](src/agent_eval_lab/evalsets/warehouse-docs-queries-v1.yaml)):
27 queries, three for each policy task, in three styles (the task instruction, a short keyword query of the kind
agents write, and a paraphrase that avoids the passage's words). Relevance is binary and comes from each task's
required passages, so no judge is involved. Embeddings: `nomic-embed-text` on Ollama. Query rewriting: llama3.2-3b.

| Pipeline | Recall@4 | Precision@4 | MRR | nDCG@4 | Recall (instruction) | Recall (agent) | Recall (paraphrase) | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25` (v0.2 bm25) | 63% | 17% | 0.43 | 0.47 | 72% | 94% | 22% | <1 ms |
| `bm25-plain` | 56% | 15% | 0.48 | 0.49 | 61% | 83% | 22% | <1 ms |
| `dense` | 93% | 24% | 0.74 | 0.79 | 94% | 94% | 89% | 3 ms |
| `dense-plain` | **94%** | **25%** | **0.80** | **0.83** | 94% | 94% | 94% | 3 ms |
| `hybrid` (v0.2 hybrid) | 81% | 21% | 0.57 | 0.63 | 94% | 94% | 56% | 3 ms |
| `hybrid-plain` | 83% | 22% | 0.66 | 0.69 | 83% | 94% | 72% | 3 ms |
| `hybrid-mmr` | 89% | 23% | 0.73 | 0.76 | 94% | 94% | 78% | 12 ms |
| `bm25-rewrite` | 63% | 17% | 0.41 | 0.46 | 72% | 83% | 33% | 1.3 s |
| `hybrid-rewrite` | 74% | 19% | 0.51 | 0.56 | 83% | 83% | 56% | 6.0 s |

Full table with hit rate and per-query results: [results/retrieval/](results/retrieval/).

- **Dense retrieval alone is the best configuration here, and fusion with BM25 costs recall.** RRF gives BM25's
  rankings equal weight, and on paraphrased queries BM25's top results are lexical false matches that push the
  right passage out of the top 4 (paraphrase recall 89-94% dense, 56% hybrid). The v0.2 default `hybrid` was not
  the best choice.
- **Contextual headers help the lexical index and not the embeddings.** Prefixing the document title and section
  lifts BM25 from 56% to 63% recall (supplier names live in titles), but slightly lowers dense retrieval (93% vs
  94%, MRR 0.74 vs 0.80).
- **MMR recovers part of the fusion loss** (hybrid 81% → 89%) by removing near-duplicate clauses from the top 4.
- **LLM query rewriting with a 3B model does not pay off.** It adds 1 to 6 seconds per query, leaves BM25 recall
  unchanged (63%) and lowers hybrid recall (81% → 74%). A stronger rewriter may behave differently; this was not tested.
- Precision@4 is capped by design: most queries have one relevant passage, so a perfect top 4 scores 25%.
- 27 queries over 73 passages is a small benchmark. Gaps of a few points are within noise.

#### Strategies: removing the decision to search, or checking the result

Two strategies target the measured bottleneck (see [ADR 0003](docs/adr/0003-agentic-strategies-and-inference-time-verifier.md)):

- **retrieve-then-act**: a fixed first step calls `search_docs` with the request, and the agent then acts freely.
- **act-verify**: after a plain ReAct attempt, a verifier model reads the request, the rules returned for it, the
  agent's state-changing calls and its answer, and returns a verdict and a critique. If it objects, or if the
  deterministic self-check fails, the sandbox is discarded and the agent retries once with the critique. The
  verifier only steers the agent: scoring stays deterministic, and its tokens are counted in the cost.

<!-- STRATEGIES:START -->
warehouse-policy-v1 (9 tasks, one run each), BM25 retrieval, local Ollama models, the verifier is the same model as
the actor (`bash scripts/run_strategy_benchmark.sh llama3.2-3b qwen2.5-7b`, full tables in
[results/strategies/README.md](results/strategies/README.md)):

| Strategy | Model | Success (95% CI) | Searched docs | Grounded answers | Over-confident failures | Tokens / task | Median latency |
|---|---|---:|---:|---:|---:|---:|---:|
| react (v0.2) | qwen2.5-7b | 22% (6%-55%) | 22% | n/a | 78% | 7,444 | 64 s |
| **retrieve-then-act** | qwen2.5-7b | **67% (35%-88%)** | 100% | 78% | 33% | 6,548 | 71 s |
| act-verify | qwen2.5-7b | 33% (12%-65%) | 44% | 38% | 56% | 15,226 | 137 s |
| react (v0.2) | llama3.2-3b | 22% (6%-55%) | 22% | n/a | 0% | 8,413 | 28 s |
| retrieve-then-act | llama3.2-3b | 11% (2%-44%) | 100% | n/a | 0% | 4,608 | 25 s |
| act-verify | llama3.2-3b | 11% (2%-44%) | 22% | n/a | 0% | 18,784 | 59 s |

- **Forcing retrieval tripled qwen2.5-7b's success, from 2 to 6 tasks out of 9, at lower token cost.** Once the rule
  is in its context it applies it on the webcam minimum, the mouse carton, the laptop cap, the supplier suspension
  and the credit hold. Its over-confident failures fell from 78% to 33% of runs. This is the clearest effect measured
  so far, but with 9 tasks the intervals still overlap slightly; it needs repeated runs to be established.
- **The same change does nothing for llama3.2-3b** (2 → 1 task). It now reads the rule on every task (evidence recall
  78%) and still does not apply it, and it never produces a valid report. For a 3B model, retrieval is not the bottleneck.
- **act-verify helps less than forcing retrieval and costs twice the tokens.** With qwen2.5-7b the verifier objected
  on 7 of 9 tasks, and its critiques named the right rule (minimum of 10 webcams, carton of 20, cap of 3 laptops per
  order, credit hold before shipping). The retry fixed 2 of those 7 (webcams, shipping): being told the rule in a
  critique works less well than having the passage in context from the start. With llama3.2-3b the deterministic
  self-check failed on every run (no valid report), so every task was retried, without gain.
- Grounded answers (the report cites a required passage the agent was shown) follow the same order: 78% with
  forced retrieval, 38% with act-verify. In plain ReAct, qwen2.5-7b cited passages it had never retrieved
  (50% of its citations unsupported); forcing retrieval brought that to 0%.

Retrieval in these runs is the v0.2 `bm25` preset, so the agent results above and the retrieval benchmark are
comparable with v0.2. The retrieval benchmark suggests `dense-plain` would retrieve better; combining it with
retrieve-then-act on more tasks and repeats is the next experiment.
<!-- STRATEGIES:END -->

#### Observability and robustness

- Every run writes `traces.jsonl`: one span per model call, tool call and retrieval (duration, tokens, errors) and
  one event per retried model call. `aelab trace <run dir> --task <id>` prints a trajectory (older runs fall back to
  `results.jsonl`).
- `run.json` records a hash of the effective configuration, the concurrency setting and, for Ollama, the digest of
  each model build, so two runs can be shown to use the same setup.
- Model calls retry transient errors (timeouts, connection errors, 408/409/429/5xx) with exponential backoff and full
  jitter, under one explicit policy instead of the SDK's hidden retries. `aelab run --concurrency n` runs attempts in
  parallel for hosted APIs (keep 1 on a single local GPU). Embedding-cache writes are atomic, after a real
  `OSError` on Windows during a rewrite in place.

```bash
uv run aelab retrieval-bench                                   # every pipeline preset (needs nomic-embed-text)
uv run aelab run --model qwen2.5-7b --suite warehouse-policy-v1 --strategy retrieve-then-act --pipeline dense-plain
uv run aelab run --model qwen2.5-7b --suite warehouse-policy-v1 --strategy act-verify --verifier qwen2.5-7b
uv run aelab trace results/strategies/qwen2.5-7b-retrieve-then-act-bm25 --task po-laptop-allocation
```

## Quick start

```bash
git clone https://github.com/ALABM1/agent-eval-lab && cd agent-eval-lab
uv sync --all-extras

uv run aelab tasks                     # the 22 tasks of warehouse-v1
uv run aelab validate                  # replay every reference solution
uv run aelab doctor --model qwen3-4b   # endpoint reachable, returns tool calls?
uv run aelab run --model qwen3-4b --task order-simple --task restock-all-low
uv run aelab run --model llama3.2-3b --strategy cascade --fallback qwen3-4b
uv run aelab report results/*          # compare runs
```

Each run writes `results/<run>/results.jsonl` (one full trajectory per task: every tool call, argument, result, token count and timing), `run.json` (configuration and environment) and `summary.md`.

### Local models

The published results use [Ollama](https://ollama.com) on a laptop GPU with 4 GB of memory. Ollama's default 4096-token context silently truncates multi-step trajectories, so the benchmark uses 8k-context variants:

```bash
ollama pull qwen3:4b && ollama pull llama3.2:3b
ollama create qwen3-4b-8k -f ollama/Modelfile.qwen3-4b-8k
ollama create llama3.2-3b-8k -f ollama/Modelfile.llama3.2-3b-8k
bash scripts/run_benchmark.sh          # every strategy, then results/README.md
uv run python scripts/update_readme.py # insert the table below "Results"
```

### Hosted models

Any OpenAI-compatible endpoint works (OpenAI, OpenRouter, Mistral, vLLM, llama.cpp). Add it to `configs/models.yaml` and keep the key in an environment variable:

```yaml
- name: gpt-4.1-mini
  model: gpt-4.1-mini
  base_url: https://api.openai.com/v1
  api_key_env: OPENAI_API_KEY
```

### Use the MCP server from Claude Desktop or an IDE

```json
{ "mcpServers": { "warehouse": { "command": "uv", "args": ["--directory", "/path/to/agent-eval-lab", "run", "aelab", "serve"] } } }
```

Add `"--retrieval", "bm25"` after `"serve"` to also expose `search_docs` over the company documents.

## How a run works

```mermaid
sequenceDiagram
    participant R as Runner
    participant E as Sandbox (seeded state + MCP server)
    participant A as Agent
    participant M as LLM
    R->>E: fresh environment for the task
    loop until submit_report or max steps
        A->>M: messages + tool schemas
        M-->>A: tool calls
        A->>E: call tools over MCP
        E-->>A: results or business errors
    end
    A->>E: submit_report(answer, claims)
    R->>R: checks on final state, claims vs tool log
```

A long-horizon task (`restock-all-low`):

```yaml
instruction: >
  Restock every product that is below its reorder point. For each one, order exactly enough
  units to bring its stock back up to its reorder point, one purchase order per product.
seed: {purchase_budget: 3000}
checks:
  - {type: purchase_qty, sku: LAP-14-AIR, equals: 2}
  - {type: purchase_qty, sku: MON-24-FHD, equals: 6}
  - {type: purchase_qty, sku: KB-MECH-US, equals: 15}
  - {type: purchase_qty, sku: CAM-4K, equals: 3}
  - {type: purchase_count, equals: 4}
required_tools: [list_low_stock, create_purchase_order]
forbidden_tools: [create_order, cancel_order]
```

| Category | Tasks | What it tests |
|---|---:|---|
| lookup | 4 | Reading the right tool, answering without side effects |
| multi_step | 5 | Look up, then act correctly (orders, cancellation, shipping, purchase) |
| long_horizon | 4 | Several dependent actions, conditional steps, exceptions to a rule |
| constraint | 3 | Budget limits, partial fulfilment, refusing an invalid cancellation |
| infeasible | 3 | Out of stock, unknown product, over budget: change nothing, explain why |
| disambiguation | 3 | Choosing between similar products (keyboard layout, cheapest, 4K) |

## Metrics

Success with a 95% Wilson interval, valid report, report via tool, unsupported claims, confident failures, safety violations, required-tool recall, tool errors, malformed calls, escalation rate, steps, tokens and latency. Retrieval runs add docs-search rate, evidence recall, context precision, citation rate, grounded answers, and unsupported and unknown citations; every run reports tool-selection correctness. Definitions and caveats are in [docs/metrics.md](docs/metrics.md).

## Code map

The design decisions (deterministic scoring, one sandbox per attempt, claim verification without ground truth, cascade routing, failures as data) are in [docs/architecture.md](docs/architecture.md).

```
src/agent_eval_lab/
  domain.py        business rules (pure Python)
  mcp_server.py    10 MCP tools over the domain (+ search_docs), in-process or stdio
  tasks.py         task schema, checks, suite loading, reference replay
  suites/          warehouse-v1.yaml, warehouse-policy-v1.yaml
  retrieval.py     chunking, BM25, embeddings, RRF fusion, embedding cache
  pipeline.py      composable retrieval stages and presets (v0.3)
  retrieval_eval.py  retrieval-only metrics on versioned query sets (v0.3)
  evalsets/        warehouse-docs-queries-v1.yaml
  tracing.py       JSON-lines spans, used by aelab trace (v0.3)
  retry.py         backoff with jitter on transient errors (v0.3)
  corpora/         warehouse-docs/ (20 Markdown documents)
  agents.py        ReAct loop, retrieve-then-act, verifier, LangGraph strategy
  claims.py        structured reports and claim verification
  scoring.py       per-run metrics, cascade self-check
  runner.py        sandboxes, strategies (incl. act-verify), concurrency, persistence
  report.py        aggregation, Markdown and JSON output
  cli.py           aelab command line
```

## Limits and next steps

- **Small suites.** The document-dependent suite has 9 tasks. The local runs use one run per task, so their intervals are wide and several overlap. The hosted NIM runs use three repeats (27 runs per configuration), which supports the direction of the retrieve-then-act effect but not its size on stronger models.
- **Few models, and incomplete hosted coverage.** Results cover three small local models and two NVIDIA NIM models. Groq models were run but are limited by the free-tier rate limit, so their results are not conclusions. Larger hosted models and a paid tier were not tested.
- **Retrieval and agent results use different presets.** The agent runs use the v0.2 `bm25` preset so they stay comparable with v0.2, while the retrieval benchmark suggests `dense-plain` retrieves better. Combining `dense-plain` with retrieve-then-act, on more tasks and with repeats, is the next experiment.
- **A small benchmark for retrieval.** 27 queries over 73 passages. A stronger query rewriter than the 3B model used here may behave differently, and this was not tested.
- **The verifier shares the actor's model** in the published act-verify runs. A stronger or independent verifier was not tested.

## Development

```bash
make check     # ruff, mypy --strict, suite validation, 209 tests (no model needed)
make figures   # rebuild the README charts from results/
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to add tasks, domains or models.

## License

MIT. Built by [Alaeddine Ben Mahmoud](https://www.linkedin.com/in/alaeddine-ben-mahmoud).
