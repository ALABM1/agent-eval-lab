# ADR 0003: retrieve-then-act and act-verify as strategies; the verifier is not a scorer

Status: accepted (v0.3)

## Context
v0.2 runs show that agents rarely decide to search the documents (2 of 9 tasks), and that a
7B model often reports success on failed tasks. Two architectural answers are compared:
remove the decision to search, or check the result against the rules before accepting it.

## Decision
- `retrieve-then-act`: a fixed first step calls `search_docs` with the instruction and puts the
  result in the conversation (step 0 of the trajectory); the agent then acts freely.
- `act-verify`: the actor runs as ReAct; a verifier model reads the request, the rules returned for
  it, the actor's state-changing calls and its answer, and returns `{"compliant", "critique"}`. The
  deterministic self-check of the cascade is applied too. On an objection, the sandbox is discarded
  and the actor retries once on a fresh one with the critique appended. One verifier call, one retry.
- Both implement the existing `Strategy` protocol and are scored by the unchanged deterministic scorer.
  The verifier's own search is kept out of the scored trajectory; its tokens are recorded as
  `overhead_usage` and counted in the token metric.

## Consequences
- Strategy comparisons stay on identical tasks, sandboxes and metrics.
- The verifier is an LLM, so its verdicts can be wrong; that only changes the agent's behaviour,
  never the score. Its verdict and critique are saved in `notes` for inspection.
- Discarding the sandbox assumes a dry-run or staging environment, as the cascade already does.
