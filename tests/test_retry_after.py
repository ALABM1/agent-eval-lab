"""The retry policy waits as long as the server asks, instead of retrying a rate limit at once."""

from __future__ import annotations

import asyncio

import httpx
import openai

from agent_eval_lab.retry import RetryPolicy, retry_async, server_hint_s


def _rate_limit(message: str, headers: dict[str, str] | None = None) -> openai.RateLimitError:
    request = httpx.Request("POST", "https://api.example.test/v1/chat/completions")
    response = httpx.Response(429, request=request, headers=headers or {})
    return openai.RateLimitError(message, response=response, body=None)


def test_hint_from_message_seconds() -> None:
    exc = _rate_limit("Rate limit reached on tokens per minute. Please try again in 2.0325s. Need more tokens?")
    assert server_hint_s(exc) == 2.0325


def test_hint_from_message_minutes_and_seconds() -> None:
    assert server_hint_s(_rate_limit("Please try again in 1m3.5s.")) == 63.5


def test_hint_from_message_milliseconds() -> None:
    assert server_hint_s(_rate_limit("Please try again in 250ms.")) == 0.25


def test_hint_from_retry_after_header() -> None:
    assert server_hint_s(_rate_limit("slow down", {"retry-after": "7"})) == 7.0


def test_no_hint_when_the_server_says_nothing() -> None:
    assert server_hint_s(_rate_limit("too many requests")) is None
    assert server_hint_s(ValueError("boom")) is None


def test_retry_waits_at_least_the_server_hint() -> None:
    waits: list[float] = []
    calls = {"n": 0}

    async def fn() -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise _rate_limit("Please try again in 2.0s.")
        return "ok"

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    result = asyncio.run(retry_async(fn, RetryPolicy(), sleep=fake_sleep, rng=lambda: 0.0))
    assert result == "ok"
    assert waits and waits[0] >= 2.0


def test_hint_is_capped() -> None:
    waits: list[float] = []
    calls = {"n": 0}

    async def fn() -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise _rate_limit("Please try again in 3h.")
        return "ok"

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    asyncio.run(retry_async(fn, RetryPolicy(hint_cap_s=30.0), sleep=fake_sleep, rng=lambda: 0.0))
    assert waits[0] <= 30.25
