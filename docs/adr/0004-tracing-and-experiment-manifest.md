# ADR 0004: JSON-lines spans and an experiment manifest, without an OpenTelemetry dependency

Status: accepted (v0.3)

## Context
`results.jsonl` records outcomes per attempt but not where the time went (model calls vs tool
calls vs retrieval), and `run.json` cannot prove that two runs used the same configuration and
model build.

## Decision
- A small tracer (`tracing.py`) writes one span per model call, tool call and retrieval to
  `traces.jsonl` in the run directory: run, task, repeat, kind, name, start offset, duration,
  tokens, ok/error. The current tracer travels in a `contextvars.ContextVar`, so agents and models
  emit spans without new parameters and emit nothing when no tracer is active (tests, library use).
- `aelab trace <run> --task <id>` prints a trajectory from the spans, or from `results.jsonl` for
  runs recorded before v0.3.
- `run.json` gains a manifest: a hash of the effective configuration, the package version, and,
  for Ollama endpoints, the model digests reported by `/api/tags`.

## Consequences
- No new dependency and no collector to run. The span fields map directly onto OpenTelemetry
  attributes if an exporter is wanted later.
- Spans are written as they end, so an interrupted run keeps its trace up to the interruption.
