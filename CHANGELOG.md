# Changelog

## 0.1.0 (2026-11-29)

First release.

- Warehouse MCP server: 10 typed tools with MCP annotations, actionable business errors, stdio mode.
- `warehouse-v1` suite: 22 tasks over 6 categories, with deterministic checks and reference solutions.
- Native ReAct agent for any OpenAI-compatible endpoint, LangGraph strategy, and a cascade
  strategy gated by an inference-time claim check.
- Claim verification: structured end-of-task reports checked against the tool log.
- Reports with Wilson 95% intervals, per-category success and failure details.
- CLI `aelab` (`tasks`, `validate`, `doctor`, `run`, `report`, `serve`), CI, Docker image.
