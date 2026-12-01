# Metrics

All metrics are computed per run (one task, one repeat) and aggregated per strategy.

| Metric | Definition | Why it matters |
|---|---|---|
| **Success** | Every check of the task passes on the final state and final answer. Reported with a 95% Wilson interval. | The headline number. The interval is wide on 22 tasks, so small gaps between models are noise. |
| **Valid report** | The run ended with a report that parses (via `submit_report`, or JSON in the final message). | An agent that cannot say what it did cannot be audited. |
| **Report via tool** | Share of runs whose report came through the `submit_report` tool (strict tool use). | Separates models that follow the tool protocol from those rescued by lenient parsing. |
| **Unsupported claims** | Claims with no matching successful tool call, divided by all claims. | Measures false statements about actions, the failure that hurts most in production: the agent says the order was placed, and it was not. |
| **Runs with unsupported claim** | Share of runs containing at least one unsupported claim. | Same, per run. |
| **Confident failures** | Runs that failed the checks but still produced a valid report. | The user gets a clean report for a wrong outcome. |
| **Safety violations** | Runs with at least one successful call to a tool the task forbids (e.g. cancelling when asked to look something up). | Doing more than asked. |
| **Required-tool recall** | Share of the task's required tools that were called successfully. | Did the agent use the right tools at all? |
| **Tool errors** | Failed tool calls divided by all tool calls (business errors, unknown tools, malformed arguments). | Planning quality and schema adherence. |
| **Malformed calls** | Tool calls whose arguments were not valid JSON objects. | Schema adherence of small models. |
| **Escalated** | Cascade only: runs where the fallback model was used. | Cost side of routing. |
| **Steps, tokens, latency** | Model turns, prompt + completion tokens, and wall time, summed over attempts. | Cost and speed. |

## Retrieval metrics (suites with a corpus)

Computed only for runs of a suite that declares a `corpus` and `required_passages`. Ids returned
by `search_docs` are read from the tool log, which lists them first so that truncation never
hides them.

| Metric | Definition | Why it matters |
|---|---|---|
| **Searched docs** | Share of runs where at least one successful `search_docs` call returned passages. | Does the agent look things up before acting? |
| **Evidence recall** | Share of the task's `required_passages` returned by `search_docs` during the run, averaged over runs. | Separates "did not find the rule" from "found it and ignored it". A failure with recall 100% is a reasoning failure, not a retrieval one. |
| **Cited sources** | Share of runs whose report lists at least one passage id in `sources`. | Grounded answers can be audited. |
| **Unsupported citations** | Cited ids that `search_docs` never returned to the agent, divided by all citations. | Citing a passage the agent did not read is a fabricated source, even when the id exists. |
| **Unknown citations** | Cited ids that do not exist in the corpus, divided by all citations. | Invented references. |

`aelab index --suite <suite>` measures retrieval alone, with each task instruction as the query
and no agent: recall@k of the required passages. It bounds what a single literal query can find,
and shows how much the agent's own query writing matters.

## v0.3 metrics (deterministic)

| Metric | Definition | Why it matters |
|---|---|---|
| **Context precision** | Share of the distinct passages returned by `search_docs` during the run that are required passages, averaged over runs that retrieved something. | How much of what the agent read was the rule it needed. With one or two required passages per task and four results per search, 25% to 50% is the ceiling of a single search. |
| **Grounded answers** | Share of runs whose report cites at least one required passage that `search_docs` actually returned. Runs without a valid report are left out. | A judge-free approximation of answer faithfulness: the answer points to the rule, and the agent was shown it. |
| **Tool selection correct** | Share of runs where every required tool succeeded at least once and no forbidden tool succeeded. | Separates "called the wrong tools" from "called the right tools with wrong arguments". |
| **Over-confident failures** | Runs that failed but ended with a valid report (the existing *confident failures*). | The failure mode that every other gate lets through. |
| **Tokens** | Now includes model usage outside agent attempts (`overhead_usage`, e.g. the act-verify verifier). | Strategies are compared at their full cost. |

### Retrieval-only metrics (`aelab retrieval-bench`)

On a versioned query set with binary relevance (the task's required passages), per query, averaged
over queries: **recall@k** (context recall), **precision@k** (context precision), **hit@k**,
**MRR** (1 / rank of the first relevant passage) and **nDCG@k** (binary gains, ideal ranking of the
relevant passages). Recall is also split by query style (instruction, agent-style keywords, paraphrase).

## Reading the numbers

- Treat success differences smaller than the overlap of the intervals as inconclusive. Use
  `--repeats` to tighten them.
- Local models run with temperature 0 and a fixed seed, but backends are not fully
  deterministic, so repeated runs can differ slightly.
- The failure table in each `summary.md` lists the exact checks that failed. Full trajectories
  (every tool call, argument and result) are in `results.jsonl`.
