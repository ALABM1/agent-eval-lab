# Small runtime image for aelab. Models are reached over HTTP (Ollama, vLLM, OpenAI...),
# e.g. docker run --rm -v "$PWD/results:/app/results" --add-host=host.docker.internal:host-gateway \
#   agent-eval-lab run --model qwen3-4b --config configs/models.docker.yaml
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY configs ./configs
RUN uv sync --frozen --no-dev

RUN useradd --create-home --uid 10001 app && mkdir -p /app/results && chown -R app /app
USER app

ENTRYPOINT ["uv", "run", "--no-sync", "aelab"]
CMD ["--help"]
