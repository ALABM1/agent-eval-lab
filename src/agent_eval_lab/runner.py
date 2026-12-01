"""Run a suite against a strategy and write one JSON line per (task, repeat)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import platform
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from mcp.client.client import Client
from pydantic import BaseModel, Field

from agent_eval_lab import __version__, tracing
from agent_eval_lab.agents import ReActAgent, langgraph_attempt, verify_attempt
from agent_eval_lab.domain import Warehouse, WarehouseState
from agent_eval_lab.fixtures import build_state
from agent_eval_lab.llm import ChatModel, ModelError, ModelSpec
from agent_eval_lab.mcp_server import ReportBox, build_server
from agent_eval_lab.retrieval import Retriever
from agent_eval_lab.scoring import RunScore, score, self_check
from agent_eval_lab.tasks import Suite, Task
from agent_eval_lab.toolsession import ToolSession
from agent_eval_lab.trajectory import Attempt, Usage

log = logging.getLogger(__name__)


# ----------------------------------------------------------------------------- environment
@dataclass
class Env:
    initial: WarehouseState
    warehouse: Warehouse
    tools: ToolSession


@asynccontextmanager
async def environment(task: Task, retriever: Retriever | None = None) -> AsyncIterator[Env]:
    """A fresh, isolated warehouse + MCP server for one attempt. The (read-only) retriever is
    shared across attempts; the warehouse state never is."""
    initial = build_state(task.seed)
    warehouse = Warehouse(initial.model_copy(deep=True))
    async with Client(build_server(warehouse, ReportBox(), retriever)) as client:
        yield Env(initial=initial, warehouse=warehouse, tools=ToolSession(client))


def _with_retrieval(label: str, retriever: Retriever | None) -> str:
    """Runs with a retriever are labelled by mode (``react:qwen3-4b+bm25``) so they compare
    side by side in reports; runs without one keep the v0.1 labels."""
    return f"{label}+{retriever.label}" if retriever is not None else label


async def _bounded(run: Callable[[Attempt], Awaitable[Attempt]], model: str, timeout_s: float) -> Attempt:
    """Run one attempt with a deadline. The agent writes into ``attempt`` as it goes, so a
    timeout or crash still keeps the partial trajectory (tool calls, tokens, steps)."""
    attempt = Attempt(model=model)
    started = time.perf_counter()
    try:
        return await asyncio.wait_for(run(attempt), timeout=timeout_s)
    except TimeoutError:
        attempt.stop_reason = "timeout"
        attempt.error = f"exceeded {timeout_s:.0f}s"
    except Exception as exc:  # a crash in one task must not stop the suite
        log.exception("attempt crashed")
        attempt.stop_reason = "crashed"
        attempt.error = f"{type(exc).__name__}: {exc}"
    attempt.wall_ms = (time.perf_counter() - started) * 1000
    return attempt


# ----------------------------------------------------------------------------- strategies
class Outcome(BaseModel):
    attempts: list[Attempt]
    initial: WarehouseState
    final: WarehouseState
    escalated: bool = False
    overhead: Usage = Field(default_factory=Usage, description="Model usage outside agent attempts (verifier)")
    notes: list[str] = Field(default_factory=list, description="Strategy decisions, e.g. the verifier's critique")


class Strategy(Protocol):
    label: str

    async def solve(self, task: Task, timeout_s: float) -> Outcome: ...


class SingleAgent:
    def __init__(self, agent: ReActAgent, retriever: Retriever | None = None) -> None:
        self.agent = agent
        self.retriever = retriever
        self.label = _with_retrieval(f"react:{agent.model.name}", retriever)

    async def solve(self, task: Task, timeout_s: float) -> Outcome:
        async with environment(task, self.retriever) as env:
            attempt = await _bounded(lambda a: self.agent.run(task, env.tools, a), self.agent.model.name, timeout_s)
            return Outcome(attempts=[attempt], initial=env.initial, final=env.warehouse.snapshot())


class Cascade:
    """Try a cheap model first. If its own trajectory fails the self-check (no valid report, an
    unsupported claim or an unreported change), discard that sandbox and retry with a stronger
    model. Assumes the environment is a sandbox that can be thrown away (dry-run / staging)."""

    def __init__(self, primary: ReActAgent, fallback: ReActAgent, retriever: Retriever | None = None) -> None:
        self.primary, self.fallback = primary, fallback
        self.retriever = retriever
        self.label = _with_retrieval(f"cascade:{primary.model.name}->{fallback.model.name}", retriever)

    async def solve(self, task: Task, timeout_s: float) -> Outcome:
        async with environment(task, self.retriever) as env:
            first = await _bounded(lambda a: self.primary.run(task, env.tools, a), self.primary.model.name, timeout_s)
            if self_check(first):
                return Outcome(attempts=[first], initial=env.initial, final=env.warehouse.snapshot())
        async with environment(task, self.retriever) as env:
            second = await _bounded(
                lambda a: self.fallback.run(task, env.tools, a), self.fallback.model.name, timeout_s
            )
            return Outcome(
                attempts=[first, second], initial=env.initial, final=env.warehouse.snapshot(), escalated=True
            )


class ActVerify:
    """Act, then verify, then at most one corrected retry.

    The actor runs as plain ReAct. A verifier model then reads the request, the company rules
    returned by ``search_docs`` for that request, the actor's state-changing calls and its answer,
    and says whether they comply. The deterministic ``self_check`` of the cascade is applied too.
    If either objects, the sandbox is discarded and the actor runs once more on a fresh one with
    the critique appended to the request. Cost is capped: one verifier call, one retry.
    Like the cascade, this assumes a sandbox that can be thrown away (dry run / staging)."""

    def __init__(self, actor: ReActAgent, verifier: ChatModel, retriever: Retriever | None = None) -> None:
        self.actor, self.verifier = actor, verifier
        self.retriever = retriever
        self.label = _with_retrieval(f"act-verify:{actor.model.name}", retriever)

    async def solve(self, task: Task, timeout_s: float) -> Outcome:
        overhead = Usage()
        notes: list[str] = []
        async with environment(task, self.retriever) as env:
            first = await _bounded(lambda a: self.actor.run(task, env.tools, a), self.actor.model.name, timeout_s)
            problems: list[str] = []
            if not self_check(first):
                problems.append("The previous attempt did not end with a valid report that matches its actions.")
            try:
                compliant, critique, usage = await asyncio.wait_for(
                    verify_attempt(task, first, env.tools, self.verifier), timeout=timeout_s
                )
                overhead.add(usage)
                notes.append(f"verifier: compliant={compliant} {critique}".strip())
                if compliant is False and critique:
                    problems.append(critique)
            except (ModelError, TimeoutError) as exc:
                notes.append(f"verifier failed: {type(exc).__name__}")
            if not problems:
                return Outcome(
                    attempts=[first],
                    initial=env.initial,
                    final=env.warehouse.snapshot(),
                    overhead=overhead,
                    notes=notes,
                )
        retry = task.model_copy(
            update={
                "instruction": task.instruction.strip()
                + "\n\nA reviewer checked a previous attempt at this request and found: "
                + " ".join(problems)
                + " Take this into account."
            }
        )
        async with environment(task, self.retriever) as env:
            second = await _bounded(lambda a: self.actor.run(retry, env.tools, a), self.actor.model.name, timeout_s)
            return Outcome(
                attempts=[first, second],
                initial=env.initial,
                final=env.warehouse.snapshot(),
                escalated=True,
                overhead=overhead,
                notes=notes,
            )


class LangGraphAgent:
    def __init__(self, spec: ModelSpec, prompt_suffix: str = "", retriever: Retriever | None = None) -> None:
        from agent_eval_lab.agents import SYSTEM_PROMPT

        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("LangGraph strategy needs: pip install 'agent-eval-lab[langgraph]'") from exc
        import os

        key = os.environ.get(spec.api_key_env, "") if spec.api_key_env else "not-needed"
        self.spec = spec
        self.prompt = SYSTEM_PROMPT + (("\n" + prompt_suffix) if prompt_suffix else "")
        self.chat = ChatOpenAI(
            model=spec.model,
            base_url=spec.base_url,
            api_key=key or "not-needed",
            temperature=spec.temperature,
            max_tokens=spec.max_tokens,
            timeout=spec.timeout_s,
            max_retries=spec.max_retries,
        )
        self.retriever = retriever
        self.label = _with_retrieval(f"langgraph:{spec.name}", retriever)

    async def solve(self, task: Task, timeout_s: float) -> Outcome:
        async with environment(task, self.retriever) as env:
            attempt = await _bounded(
                lambda a: langgraph_attempt(task, env.tools, self.chat, self.prompt, a), self.spec.name, timeout_s
            )
            return Outcome(attempts=[attempt], initial=env.initial, final=env.warehouse.snapshot())


# ----------------------------------------------------------------------------- results
class TaskResult(BaseModel):
    run_id: str
    suite: str
    suite_version: str
    strategy: str
    task_id: str
    category: str
    repeat: int
    escalated: bool
    score: RunScore
    attempts: list[Attempt]
    final_state_digest: dict[str, Any] = Field(description="Compact view of orders and POs after the run")
    # v0.3. Defaults keep results written by v0.1 and v0.2 loadable.
    overhead_usage: Usage = Field(default_factory=Usage, description="Model usage outside agent attempts")
    notes: list[str] = Field(default_factory=list)

    @property
    def final_attempt(self) -> Attempt:
        return self.attempts[-1]


def _digest(state: WarehouseState) -> dict[str, Any]:
    return {
        "orders": {
            k: {"customer": o.customer, "status": o.status, "lines": {line.sku: line.qty for line in o.lines}}
            for k, o in state.orders.items()
        },
        "purchase_orders": {k: {"sku": p.sku, "qty": p.qty} for k, p in state.purchase_orders.items()},
        "purchase_budget": state.purchase_budget,
    }


async def run_suite(
    suite: Suite,
    strategy: Strategy,
    out_dir: Path,
    *,
    repeats: int = 1,
    timeout_s: float = 300.0,
    task_ids: list[str] | None = None,
    on_result: Callable[[TaskResult], None] | None = None,
    extra_meta: dict[str, Any] | None = None,
    concurrency: int = 1,
) -> list[TaskResult]:
    """Run every (repeat, task) pair. With ``concurrency`` above 1, up to that many attempts run at
    once (each in its own sandbox) and results are written in completion order."""
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    tasks = [t for t in suite.tasks if not task_ids or t.id in task_ids]
    if task_ids and len(tasks) != len(set(task_ids)):
        missing = set(task_ids) - {t.id for t in tasks}
        raise ValueError(f"unknown task ids: {sorted(missing)}")
    _prepare(out_dir)
    retriever = getattr(strategy, "retriever", None)
    corpus_ids: set[str] | None = None
    if retriever is not None:
        await retriever.prepare()  # embed the corpus once, before the clock starts for any task
        corpus_ids = retriever.ids
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    config = {
        "tool_version": __version__,
        "suite": suite.name,
        "suite_version": suite.version,
        "strategy": strategy.label,
        "repeats": repeats,
        "timeout_s": timeout_s,
        "concurrency": concurrency,
        "tasks": [t.id for t in tasks],
        "retrieval": retriever.describe() if retriever is not None else None,
        **(extra_meta or {}),
    }
    meta = {
        "run_id": run_id,
        **config,
        "config_hash": config_hash(config),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "started_at": datetime.now(UTC).isoformat(),
    }
    (out_dir / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    results: list[TaskResult] = []
    gate = asyncio.Semaphore(concurrency)
    tracing.start(out_dir / tracing.TRACE_FILE, run_id)

    async def one(repeat: int, task: Task) -> TaskResult:
        async with gate:
            with tracing.task_scope(task.id, repeat):
                outcome = await strategy.solve(task, timeout_s)
        return TaskResult(
            run_id=run_id,
            suite=suite.name,
            suite_version=suite.version,
            strategy=strategy.label,
            task_id=task.id,
            category=task.category,
            repeat=repeat,
            escalated=outcome.escalated,
            score=score(task, outcome.attempts[-1], outcome.initial, outcome.final, corpus_ids),
            attempts=outcome.attempts,
            final_state_digest=_digest(outcome.final),
            overhead_usage=outcome.overhead,
            notes=outcome.notes,
        )

    try:
        with (out_dir / "results.jsonl").open("w", encoding="utf-8") as fh:
            jobs = [one(repeat, task) for repeat in range(repeats) for task in tasks]
            for next_done in asyncio.as_completed(jobs) if concurrency > 1 else jobs:
                result = await next_done
                fh.write(result.model_dump_json() + "\n")
                fh.flush()
                results.append(result)
                if on_result:
                    on_result(result)
    finally:
        tracing.stop()
    meta["finished_at"] = datetime.now(UTC).isoformat()
    (out_dir / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return results


def config_hash(config: dict[str, Any]) -> str:
    """Short, stable hash of everything that defines a run (not timestamps or the host)."""
    blob = json.dumps(config, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def _prepare(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)


def load_results(path: Path) -> list[TaskResult]:
    file = path / "results.jsonl" if path.is_dir() else path
    with file.open(encoding="utf-8") as fh:
        return [TaskResult.model_validate_json(line) for line in fh if line.strip()]
