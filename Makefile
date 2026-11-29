.PHONY: install lint format typecheck test check validate bench docker

install:      ## Install with all extras and dev tools
	uv sync --all-extras

lint:         ## Ruff lint + format check
	uv run ruff check . && uv run ruff format --check .

format:       ## Auto-format
	uv run ruff format . && uv run ruff check . --fix

typecheck:    ## mypy --strict
	uv run mypy

test:         ## Unit and end-to-end tests (no model needed)
	uv run pytest --cov=agent_eval_lab --cov-report=term-missing

validate:     ## Prove every task is solvable by its reference solution
	uv run aelab validate

check: lint typecheck validate test

bench:        ## Reproduce README results on local Ollama models
	bash scripts/run_benchmark.sh

docker:
	docker build -t agent-eval-lab .
