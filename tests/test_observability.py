"""v0.3 observability and robustness: spans, trace viewer, manifest, retry policy, concurrency,
v0.3 metrics, and loading of results written by earlier versions."""

import asyncio
import json
from pathlib import Path

import openai
import pytest
from typer.testing import CliRunner

from agent_eval_lab import tracing
from agent_eval_lab.agents import ReActAgent
from agent_eval_lab.cli import app
from agent_eval_lab.llm import ScriptedModel
from agent_eval_lab.report import summarise, to_markdown
from agent_eval_lab.retrieval import Retriever, load_corpus
from agent_eval_lab.retry import RetryPolicy, is_transient, retry_async
from agent_eval_lab.runner import SingleAgent, config_hash, load_results, run_suite
from agent_eval_lab.tasks import Suite, load_suite

ROOT = Path(__file__).resolve().parent.parent
POLICY = load_suite("warehouse-policy-v1")
cli = CliRunner()


def _webcam_suite() -> Suite:
    task = next(t for t in POLICY.tasks if t.id == "po-webcam-minimum")
    return Suite(name=POLICY.name, version=POLICY.version, corpus=POLICY.corpus, tasks=[task])


def _script() -> list[str | list[tuple[str, dict[str, object] | str]]]:
    return [
        [("search_docs", {"query": "webcam minimum order", "k": 3})],
        [("create_purchase_order", {"sku": "CAM-4K", "qty": 10})],
        [
            (
                "submit_report",
                {
                    "report": {
                        "answer": "Raised 10 CAM-4K (Visiona minimum).",
                        "claims": [{"kind": "purchase_order_created", "sku": "CAM-4K", "qty": 10}],
                        "sources": ["supplier-visiona#3"],
                    }
                },
            )
        ],
    ]


async def test_run_writes_spans_and_a_manifest(tmp_path: Path) -> None:
    retriever = Retriever(load_corpus("warehouse-docs"), "bm25", corpus="warehouse-docs")
    (res,) = await run_suite(_webcam_suite(), SingleAgent(ReActAgent(ScriptedModel(_script())), retriever), tmp_path)
    spans = tracing.read(tmp_path, "po-webcam-minimum", 0)
    kinds = [s["kind"] for s in spans]
    assert kinds.count("retrieval") == 1 and kinds.count("tool") == 2
    assert all(s["run_id"] == res.run_id and s["duration_ms"] >= 0 for s in spans)
    meta = json.loads((tmp_path / "run.json").read_text(encoding="utf-8"))
    assert len(meta["config_hash"]) == 16 and meta["concurrency"] == 1
    # the tracer is deactivated after the run: nothing is written outside it
    with tracing.span("tool", "outside"):
        pass
    assert len(tracing.read(tmp_path)) == len(spans)
    # v0.3 metrics on a grounded, correct run
    assert res.score.grounded_answer is True and res.score.tool_selection_ok is True
    assert res.score.context_precision == round(1 / res.score.passages_retrieved, 4)


def test_config_hash_ignores_key_order() -> None:
    assert config_hash({"a": 1, "b": [1, 2]}) == config_hash({"b": [1, 2], "a": 1})
    assert config_hash({"a": 1}) != config_hash({"a": 2})


async def test_span_records_errors_and_reraises(tmp_path: Path) -> None:
    tracing.start(tmp_path / "t.jsonl", "r1")
    try:
        with tracing.task_scope("t", 0), pytest.raises(ValueError), tracing.span("model", "m"):
            raise ValueError("boom")
        tracing.event("retry", "m", retry=1)
    finally:
        tracing.stop()
    rows = tracing.read(tmp_path / "t.jsonl")
    assert rows[0]["ok"] is False and "boom" in rows[0]["error"] and rows[0]["task_id"] == "t"
    assert rows[1]["kind"] == "retry"


def test_trace_command_reads_spans_and_old_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from agent_eval_lab import cli as cli_module

    monkeypatch.setattr(cli_module.console, "width", 200)
    asyncio.run(
        run_suite(_webcam_suite(), SingleAgent(ReActAgent(ScriptedModel(_script())), Retriever.from_corpus()), tmp_path)
    )
    out = cli.invoke(app, ["trace", str(tmp_path), "--task", "po-webcam-minimum"])
    assert out.exit_code == 0 and "search_docs" in out.output and "create_purchase_order" in out.output
    old = cli.invoke(app, ["trace", str(ROOT / "results" / "qwen3-4b"), "--task", "lookup-stock"])
    assert old.exit_code == 0 and "before v0.3" in old.output
    missing = cli.invoke(app, ["trace", str(tmp_path), "--task", "nope"])
    assert missing.exit_code == 1


# ----------------------------------------------------------------------------- retries
def _status_error(code: int) -> openai.APIStatusError:
    import httpx

    req = httpx.Request("POST", "http://x/v1/chat/completions")
    return openai.APIStatusError("err", response=httpx.Response(code, request=req), body=None)


def test_transient_classification() -> None:
    assert is_transient(TimeoutError()) and is_transient(_status_error(429)) and is_transient(_status_error(503))
    assert not is_transient(_status_error(400)) and not is_transient(_status_error(401))
    assert not is_transient(ValueError("bad"))


async def test_retry_backs_off_with_jitter_then_succeeds() -> None:
    calls, waits = {"n": 0}, []

    async def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("slow")
        return "ok"

    async def no_sleep(s: float) -> None:
        waits.append(s)

    policy = RetryPolicy(max_attempts=3, base_s=1.0, max_s=1.5)
    assert await retry_async(flaky, policy, sleep=no_sleep, rng=lambda: 1.0) == "ok"
    assert waits == [1.0, 1.5]  # 1 * 2**0, then min(1.5, 1 * 2**1)


async def test_retry_gives_up_and_does_not_retry_permanent_errors() -> None:
    async def always() -> str:
        raise TimeoutError("down")

    async def no_sleep(s: float) -> None:
        return None

    with pytest.raises(TimeoutError):
        await retry_async(always, RetryPolicy(max_attempts=2), sleep=no_sleep)
    seen = {"n": 0}

    async def bad_request() -> str:
        seen["n"] += 1
        raise ValueError("400")

    with pytest.raises(ValueError):
        await retry_async(bad_request, RetryPolicy(max_attempts=5), sleep=no_sleep)
    assert seen["n"] == 1


# ----------------------------------------------------------------------------- concurrency
async def test_concurrent_run_gives_the_same_scores(tmp_path: Path) -> None:
    v1 = load_suite("warehouse-v1")
    suite = Suite(name=v1.name, version=v1.version, tasks=v1.tasks[:4])

    class Factory:
        label = "react:scripted"
        retriever = None

        async def solve(self, task, timeout_s):  # type: ignore[no-untyped-def]
            await asyncio.sleep(0.01)
            return await SingleAgent(ReActAgent(ScriptedModel(["no action"]))).solve(task, timeout_s)

    seq = await run_suite(suite, Factory(), tmp_path / "seq")
    par = await run_suite(suite, Factory(), tmp_path / "par", concurrency=3)
    assert sorted((r.task_id, r.score.success) for r in seq) == sorted((r.task_id, r.score.success) for r in par)
    assert len(load_results(tmp_path / "par")) == 4
    with pytest.raises(ValueError):
        await run_suite(suite, Factory(), tmp_path / "bad", concurrency=0)


def test_old_results_still_load_and_render() -> None:
    for d in ("qwen3-4b", "rag/llama3.2-3b-bm25"):
        rs = load_results(ROOT / "results" / d)
        md = to_markdown(summarise(rs))
        assert rs and "Success" in md
        assert all(r.score.grounded_answer is None and r.overhead_usage.model_calls == 0 for r in rs)
