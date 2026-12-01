"""Retry policy: exponential backoff with full jitter, on transient errors only."""

from __future__ import annotations

import asyncio
import random
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")

TRANSIENT_STATUS = frozenset({408, 409, 429})


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_s: float = 0.5
    max_s: float = 8.0
    hint_cap_s: float = 90.0  # longest wait we accept when the server says when to come back

    def delay(self, retry: int, rng: Callable[[], float] = random.random) -> float:
        """Full jitter: uniform in [0, min(max_s, base_s * 2**retry)] (retry counts from 0)."""
        return float(rng()) * min(self.max_s, self.base_s * 2.0**retry)


def is_transient(exc: BaseException) -> bool:
    """Timeouts, connection failures, rate limits and server errors are worth retrying;
    authentication, bad requests and not-found are not."""
    if isinstance(exc, TimeoutError | ConnectionError):
        return True
    try:
        import openai
    except ImportError:  # pragma: no cover - openai is a core dependency
        return False
    if isinstance(exc, openai.APITimeoutError | openai.APIConnectionError):
        return True
    if isinstance(exc, openai.APIStatusError):
        return exc.status_code in TRANSIENT_STATUS or exc.status_code >= 500
    return False


_TRY_AGAIN = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:(\d+(?:\.\d+)?)(ms|s))?", re.IGNORECASE)


def server_hint_s(exc: BaseException) -> float | None:
    """How long the server asked us to wait, from a Retry-After header or a message such as
    "Please try again in 2.03s" (rate limits on tokens per minute), or None when it did not say."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        raw = headers.get("retry-after")
        if raw:
            try:
                return max(0.0, float(raw))
            except ValueError:
                pass
    match = _TRY_AGAIN.search(str(exc))
    if match is None:
        return None
    hours, minutes, amount, unit = match.groups()
    if not (hours or minutes or amount):
        return None
    seconds = float(hours or 0) * 3600 + float(minutes or 0) * 60
    if amount:
        seconds += float(amount) / (1000.0 if unit and unit.lower() == "ms" else 1.0)
    return seconds


async def retry_async(
    fn: Callable[[], Awaitable[T]],
    policy: RetryPolicy,
    *,
    retryable: Callable[[BaseException], bool] = is_transient,
    on_retry: Callable[[int, BaseException, float], None] | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    rng: Callable[[], float] = random.random,
) -> T:
    """Call ``fn`` until it succeeds, a non-retryable error is raised, or attempts run out
    (then the last error is raised)."""
    for attempt in range(policy.max_attempts):
        try:
            return await fn()
        except Exception as exc:
            if attempt + 1 >= policy.max_attempts or not retryable(exc):
                raise
            wait = policy.delay(attempt, rng)
            hint = server_hint_s(exc)
            if hint is not None:
                # Coming back sooner than the server asked only burns another attempt.
                wait = max(wait, min(hint, policy.hint_cap_s) + 0.25)
            if on_retry is not None:
                on_retry(attempt + 1, exc, wait)
            await sleep(wait)
    raise AssertionError("unreachable")  # pragma: no cover
