# agent-eval-lab

**Evaluate tool-calling AI agents on verifiable, multi-step business tasks over the Model Context Protocol (MCP), with or without retrieval over company documents (RAG), and check whether what an agent *reports* and *cites* matches what it *did* and *read*.**

![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![mypy](https://img.shields.io/badge/mypy-strict-blue)
![tests](https://img.shields.io/badge/tests-175%20passing-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

Agents that act on real systems fail in two ways. They get the task wrong, and, worse, they say they got it right. A demo hides both. agent-eval-lab measures both, on any OpenAI-compatible model, with scoring that needs no LLM judge.

- **An MCP server with real business rules.** A warehouse (catalog, stock, orders, purchase budget) exposed as 10 typed MCP tools with read-only and destructive annotations. Orders are atomic, stock never goes negative, shipped orders cannot be cancelled, purchases cannot exceed the budget. It runs in-process for evaluation and over stdio for any MCP client.
- **22 tasks with deterministic scoring.** From single lookups to long-horizon restocking, budget constraints, infeasible requests and ambiguous products. Success is a set of assertions on the final state and answer. Every task ships a reference solution that CI replays, and CI also proves that doing nothing fails every task.
- **Retrieval-augmented tasks (v0.2).** A second suite where the right action depends on a rule that lives only in 20 company documents (supplier contracts, shipping, cancellation and returns policies), reached through a `search_docs` MCP tool. Three modes on identical tasks: no documents, BM25, and hybrid BM25 + embeddings fused with Reciprocal Rank Fusion. Evidence recall and citation faithfulness are scored from the tool log, still with no LLM judge.
- **Claim verification.** Agents end with a structured report of the state changes they made. Each claim is matched against the tool log. Unsupported claims, unreported changes and confident failures are first-class metrics.
- **Three strategies on identical environments.** A native ReAct loop, LangGraph's prebuilt ReAct agent, and a cascade router that tries a small model first and escalates only when an inference-time self-check fails.
- **Built like a product.** Typed end to end (`mypy --strict`), 175 tests with no model or GPU needed, CI on Python 3.11 and 3.12, Docker image, reproducible benchmark script, partial trajectories kept on timeouts, one isolated sandbox per attempt.

## Results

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

### What the failures show

The trajectories explain most of the gap. All numbers below come from the files in `results/`.

- **qwen3-4b fails by thinking out loud instead of acting.** 8 of its 9 failures end with the model writing its reasoning as plain text until it hits the 1,024-token output limit per call, then does it again after the reminder. In 7 of them it never calls a tool. In `order-simple` it invents a SKU (`WM-001`) and "simulates" the tool's reply in prose. Thinking was switched off with `reasoning_effort: none`, so this is a serving-level failure mode that a task-only metric would hide. It also explains the ~300 s median latency. It gets every lookup and disambiguation task right.
- **llama3.2-3b is fast and careless.** Median latency is 26 s, but 53% of runs contain a tool error and only 5% end with a valid report. It typically stops early and answers in text, for example shipping one of three orders, or ordering 13 units where 15 were needed.
- **The cascade escalated 21 of 22 tasks, and the self-check let one wrong answer through.** On `budget-max-units`, llama3.2-3b submitted a well-formed report with no unsupported claim but bought nothing, so the self-check accepted a failed task. Claim checks catch what an agent says it did, not what it forgot to do.
- **One run per task is not enough at this scale.** The cascade's fallback is the same qwen3-4b agent on a fresh sandbox at temperature 0, yet 4 tasks that qwen3-4b passed alone failed as fallback (all hit the output limit). That run-to-run variance is why the cascade scores below qwen3-4b alone, and why the confidence intervals overlap. Repeated runs (`aelab run --repeats 3`) are the next step.

## Retrieval-augmented tasks (v0.2)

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

Success with a 95% Wilson interval, valid report, report via tool, unsupported claims, confident failures, safety violations, required-tool recall, tool errors, malformed calls, escalation rate, steps, tokens and latency. Retrieval runs add docs-search rate, evidence recall, citation rate, and unsupported and unknown citations. Definitions and caveats are in [docs/metrics.md](docs/metrics.md).

## Architecture

The design decisions (deterministic scoring, one sandbox per attempt, claim verification without ground truth, cascade routing, failures as data) are in [docs/architecture.md](docs/architecture.md).

```
src/agent_eval_lab/
  domain.py        business rules (pure Python)
  mcp_server.py    10 MCP tools over the domain (+ search_docs), in-process or stdio
  tasks.py         task schema, checks, suite loading, reference replay
  suites/          warehouse-v1.yaml, warehouse-policy-v1.yaml
  retrieval.py     chunking, BM25, embeddings, RRF fusion, embedding cache
  corpora/         warehouse-docs/ (20 Markdown documents)
  agents.py        ReAct loop, LangGraph strategy
  claims.py        structured reports and claim verification
  scoring.py       per-run metrics, cascade self-check
  runner.py        sandboxes, strategies, deadlines, persistence
  report.py        aggregation, Markdown and JSON output
  cli.py           aelab command line
```

## Development

```bash
make check     # ruff, mypy --strict, suite validation, 175 tests (no model needed)
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to add tasks, domains or models.

## License

MIT. Built by [Alaeddine Ben Mahmoud](https://www.linkedin.com/in/alaeddine-ben-mahmoud).
