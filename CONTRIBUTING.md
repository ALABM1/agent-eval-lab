# Contributing

## Setup

```bash
uv sync --all-extras
make check        # lint, mypy --strict, suite validation, tests
```

No model or GPU is needed for the test suite: agent behaviour is exercised with `ScriptedModel`.

## Adding or changing a task

1. Edit or add a YAML suite in `src/agent_eval_lab/suites/`.
2. Every task needs `checks` and a reference solution (`gold` steps and `gold_answer`).
3. Run `uv run aelab validate`. It replays every reference solution and must pass.
4. `pytest` also checks that an agent doing nothing fails every task, so checks cannot be vacuous.
5. Bump the suite `version` when expected outcomes change: results from different suite versions
   are not comparable.

## Adding a model

Add an entry to `configs/models.yaml`. Keys go in environment variables (`api_key_env`), never in
the file. Run `uv run aelab doctor --model <name>` to confirm it returns tool calls.

## Pull requests

- Keep `make check` green.
- New behaviour comes with a test.
- Results committed under `results/` must be produced by `scripts/run_benchmark.sh` from a clean
  tree, with the suite version recorded in `run.json`.
