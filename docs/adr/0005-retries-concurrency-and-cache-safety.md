# ADR 0005: Explicit retry policy, bounded concurrency, atomic cache writes

Status: accepted (v0.3)

## Context
Model calls were retried inside the OpenAI SDK, invisibly. Tasks ran one after another, which is
right for one local GPU but wastes hosted APIs. A Windows run failed with `OSError [Errno 22]`
while the embedding cache was being rewritten in place.

## Decision
- `retry.py`: exponential backoff with full jitter, a capped number of attempts, and retry only on
  transient errors (timeouts, connection errors, HTTP 408, 409, 429 and 5xx). The SDK's own retries
  are turned off so one policy applies, and each retry is logged and traced.
- `run_suite(..., concurrency=n)` / `aelab run --concurrency n`: tasks run under an
  `asyncio.Semaphore`; each attempt still gets its own sandbox, results are written as they finish.
  Default 1, which keeps local GPU runs and their latencies unchanged.
- The embedding cache is written to a temporary file and moved into place with `os.replace`,
  retried with backoff when the file is momentarily locked.

## Consequences
- Retries become measurable (spans with `retry` events) and configurable per model (`max_retries`).
- With concurrency above 1, latencies are no longer comparable with sequential runs; the manifest
  records the setting.
