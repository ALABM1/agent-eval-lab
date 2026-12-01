"""Chat models with tool calling.

Two implementations of :class:`ChatModel`:
- :class:`OpenAICompatibleModel` talks to any OpenAI-compatible ``/v1/chat/completions``
  endpoint (Ollama, vLLM, llama.cpp server, OpenAI, OpenRouter, Mistral...).
- :class:`ScriptedModel` replays canned turns. It makes the agent loop, runner and scoring
  testable in CI without any network or GPU.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from typing import Any, Protocol

from pydantic import BaseModel, Field

from agent_eval_lab import tracing
from agent_eval_lab.retry import RetryPolicy, retry_async
from agent_eval_lab.trajectory import Usage


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: str = Field(description="Raw JSON string as produced by the model")


class ChatTurn(BaseModel):
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)


class ModelError(RuntimeError):
    """The model endpoint failed after retries, or returned something unusable."""


class ChatModel(Protocol):
    name: str

    async def complete(self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]) -> ChatTurn: ...


class ModelSpec(BaseModel):
    """How to reach a model. API keys are read from the environment, never from config files."""

    name: str = Field(description="Short label used in results, e.g. qwen3-4b")
    model: str = Field(description="Model identifier sent to the endpoint, e.g. qwen3:4b")
    base_url: str = "http://localhost:11434/v1"
    api_key_env: str | None = Field(default=None, description="Environment variable holding the API key")
    temperature: float = 0.0
    max_tokens: int = 1024
    timeout_s: float = 120.0
    max_retries: int = Field(default=2, ge=0, description="Retries on transient errors (backoff with jitter)")
    seed: int | None = 7
    extra_body: dict[str, Any] = Field(default_factory=dict, description="Provider-specific options")


class OpenAICompatibleModel:
    def __init__(self, spec: ModelSpec) -> None:
        from openai import AsyncOpenAI

        api_key = os.environ.get(spec.api_key_env, "") if spec.api_key_env else ""
        if spec.api_key_env and not api_key:
            raise ModelError(f"Environment variable {spec.api_key_env} is not set for model {spec.name}")
        self.name = spec.name
        self._spec = spec
        self._client = AsyncOpenAI(
            base_url=spec.base_url,
            api_key=api_key or "not-needed",
            timeout=spec.timeout_s,
            max_retries=0,  # one retry policy, ours: visible in traces (see retry.py)
        )
        self._policy = RetryPolicy(max_attempts=spec.max_retries + 1)

    async def complete(self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]) -> ChatTurn:
        from openai import OpenAIError

        kwargs: dict[str, Any] = {
            "model": self._spec.model,
            "messages": list(messages),
            "temperature": self._spec.temperature,
            "max_tokens": self._spec.max_tokens,
        }
        if tools:
            kwargs["tools"] = list(tools)
        if self._spec.seed is not None:
            kwargs["seed"] = self._spec.seed
        if self._spec.extra_body:
            kwargs["extra_body"] = self._spec.extra_body

        def on_retry(n: int, exc: BaseException, wait: float) -> None:
            tracing.event(
                "retry", self.name, retry=n, wait_s=round(wait, 3), error=f"{type(exc).__name__}: {exc}"[:200]
            )

        with tracing.span("model", self.name) as sp:
            try:
                resp = await retry_async(
                    lambda: self._client.chat.completions.create(**kwargs), self._policy, on_retry=on_retry
                )
            except OpenAIError as exc:
                raise ModelError(f"{type(exc).__name__}: {exc}") from exc
            if resp.usage is not None:
                sp["prompt_tokens"] = resp.usage.prompt_tokens or 0
                sp["completion_tokens"] = resp.usage.completion_tokens or 0
        if not resp.choices:
            raise ModelError("endpoint returned no choices")
        msg = resp.choices[0].message
        calls = [
            ToolCall(id=tc.id or f"call_{i}", name=tc.function.name, arguments=tc.function.arguments or "{}")
            for i, tc in enumerate(msg.tool_calls or [])
            if getattr(tc, "function", None) is not None
        ]
        usage = Usage(model_calls=1)
        if resp.usage is not None:
            usage.prompt_tokens = resp.usage.prompt_tokens or 0
            usage.completion_tokens = resp.usage.completion_tokens or 0
        return ChatTurn(content=msg.content or "", tool_calls=calls, usage=usage)


class ScriptedModel:
    """Returns pre-defined turns in order. Each turn is either a text answer or a list of
    ``(tool_name, arguments)`` pairs, where arguments is a dict or a raw (possibly invalid) string."""

    def __init__(self, turns: Sequence[str | list[tuple[str, dict[str, Any] | str]]], name: str = "scripted") -> None:
        self.name = name
        self._turns = list(turns)
        self.seen_messages: list[list[dict[str, Any]]] = []

    async def complete(self, messages: Sequence[dict[str, Any]], tools: Sequence[dict[str, Any]]) -> ChatTurn:
        self.seen_messages.append([dict(m) for m in messages])
        if not self._turns:
            return ChatTurn(content="(script exhausted)", usage=Usage(model_calls=1))
        turn = self._turns.pop(0)
        usage = Usage(prompt_tokens=10, completion_tokens=5, model_calls=1)
        if isinstance(turn, str):
            return ChatTurn(content=turn, usage=usage)
        calls = [
            ToolCall(
                id=f"call_{len(self.seen_messages)}_{i}",
                name=name,
                arguments=args if isinstance(args, str) else json.dumps(args),
            )
            for i, (name, args) in enumerate(turn)
        ]
        return ChatTurn(tool_calls=calls, usage=usage)
