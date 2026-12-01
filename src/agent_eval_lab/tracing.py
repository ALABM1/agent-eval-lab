"""Structured tracing: one JSON line per span (model call, tool call, retrieval, retry).

The active tracer and the current task travel in context variables, so agents and models emit
spans without extra parameters, and emit nothing when no tracer is active (tests, library use).
``asyncio`` copies the context into each task, so concurrent tasks keep their own task scope.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

TRACE_FILE = "traces.jsonl"


class Tracer:
    def __init__(self, path: Path, run_id: str) -> None:
        self.path = path
        self.run_id = run_id
        self._t0 = time.perf_counter()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")

    def write(self, record: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, default=str) + "\n")

    def offset_ms(self) -> float:
        return round((time.perf_counter() - self._t0) * 1000, 2)


_tracer: ContextVar[Tracer | None] = ContextVar("aelab_tracer", default=None)
_task: ContextVar[dict[str, Any]] = ContextVar("aelab_task", default={})  # noqa: B039 - never mutated


def start(path: Path, run_id: str) -> Tracer:
    """Activate a tracer for the current context (the run)."""
    tracer = Tracer(path, run_id)
    _tracer.set(tracer)
    return tracer


def stop() -> None:
    _tracer.set(None)


@contextmanager
def task_scope(task_id: str, repeat: int) -> Iterator[None]:
    token = _task.set({"task_id": task_id, "repeat": repeat})
    try:
        yield
    finally:
        _task.reset(token)


def event(kind: str, name: str, **attrs: Any) -> None:
    """A point-in-time record (e.g. a retry)."""
    tracer = _tracer.get()
    if tracer is not None:
        tracer.write(
            {"run_id": tracer.run_id, **_task.get(), "kind": kind, "name": name, "at_ms": tracer.offset_ms(), **attrs}
        )


@contextmanager
def span(kind: str, name: str, **attrs: Any) -> Iterator[dict[str, Any]]:
    """Time a block. The yielded dict can be filled with attributes (tokens, ok, ...). An exception
    is recorded as ``ok: false`` with its type and message, then re-raised."""
    tracer = _tracer.get()
    extra: dict[str, Any] = dict(attrs)
    if tracer is None:
        yield extra
        return
    start_ms = tracer.offset_ms()
    started = time.perf_counter()
    try:
        yield extra
    except BaseException as exc:
        extra.setdefault("ok", False)
        extra["error"] = f"{type(exc).__name__}: {exc}"[:300]
        raise
    finally:
        extra.setdefault("ok", True)
        tracer.write(
            {
                "run_id": tracer.run_id,
                **_task.get(),
                "kind": kind,
                "name": name,
                "start_ms": start_ms,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                **extra,
            }
        )


def read(path: Path, task_id: str | None = None, repeat: int | None = None) -> list[dict[str, Any]]:
    file = path / TRACE_FILE if path.is_dir() else path
    if not file.exists():
        return []
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [
        r
        for r in rows
        if (task_id is None or r.get("task_id") == task_id) and (repeat is None or r.get("repeat") == repeat)
    ]
