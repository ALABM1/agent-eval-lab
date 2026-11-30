"""Model registry loaded from YAML (``configs/models.yaml`` by default)."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from agent_eval_lab.llm import ModelSpec
from agent_eval_lab.retrieval import EmbeddingSpec


class ModelEntry(ModelSpec):
    prompt_suffix: str = Field(default="", description="Appended to the system prompt, e.g. '/no_think' for Qwen3")


class Registry(BaseModel):
    models: list[ModelEntry]
    embedding: EmbeddingSpec | None = Field(default=None, description="Embedding endpoint for hybrid retrieval")

    def get(self, name: str) -> ModelEntry:
        for m in self.models:
            if m.name == name:
                return m
        raise KeyError(f"Unknown model {name!r}. Known: {', '.join(m.name for m in self.models)}")


def load_registry(path: Path) -> Registry:
    if not path.exists():
        raise FileNotFoundError(f"Model config not found: {path}")
    return Registry.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
