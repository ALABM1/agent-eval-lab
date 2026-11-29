import asyncio
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agent_eval_lab.agents import ReActAgent
from agent_eval_lab.cli import app
from agent_eval_lab.config import load_registry
from agent_eval_lab.llm import ModelError, ModelSpec, OpenAICompatibleModel, ScriptedModel
from agent_eval_lab.runner import SingleAgent, run_suite
from agent_eval_lab.tasks import load_suite

runner = CliRunner()


def test_version_and_tasks() -> None:
    assert "agent-eval-lab" in runner.invoke(app, ["version"]).output
    out = runner.invoke(app, ["tasks"]).output
    assert "restock-all-low" in out and "22 tasks" in out


def test_validate_builtin_suite() -> None:
    result = runner.invoke(app, ["validate"])
    assert result.exit_code == 0, result.output
    assert "all 22 tasks" in result.output


def test_validate_fails_on_a_broken_task(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "name: bad\nversion: '0'\ntasks:\n"
        "  - id: wrong-expectation\n    category: multi_step\n    instruction: x\n"
        "    checks: [{type: stock, sku: MOUSE-WL, equals: 1}]\n",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["validate", "--suite", str(bad)])
    assert result.exit_code == 1
    assert "wrong-expectation" in result.output


def test_report_command_reads_saved_runs(tmp_path: Path) -> None:
    script = [
        [("create_order", {"customer": "Acme Corp", "lines": [{"sku": "MOUSE-WL", "qty": 3}]})],
        [("submit_report", {"report": {"answer": "done", "claims": []}})],
    ]
    agent = ReActAgent(ScriptedModel(script, name="fake"))
    asyncio.run(run_suite(load_suite("warehouse-v1"), SingleAgent(agent), tmp_path, task_ids=["order-simple"]))
    md = runner.invoke(app, ["report", str(tmp_path)])
    assert md.exit_code == 0 and "react:fake" in md.output
    js = runner.invoke(app, ["report", str(tmp_path), "--json"])
    assert js.exit_code == 0 and '"success_rate"' in js.output
    out = tmp_path / "cmp.md"
    assert runner.invoke(app, ["report", str(tmp_path), "--output", str(out)]).exit_code == 0
    assert "Failures" in out.read_text(encoding="utf-8")


def test_run_rejects_unknown_strategy_and_missing_fallback(tmp_path: Path) -> None:
    cfg = tmp_path / "models.yaml"
    cfg.write_text("models:\n  - {name: m, model: m}\n", encoding="utf-8")
    assert runner.invoke(app, ["run", "--model", "m", "--strategy", "magic", "--config", str(cfg)]).exit_code != 0
    assert runner.invoke(app, ["run", "--model", "m", "--strategy", "cascade", "--config", str(cfg)]).exit_code != 0


def test_registry_lookup(tmp_path: Path) -> None:
    cfg = tmp_path / "models.yaml"
    cfg.write_text("models:\n  - {name: a, model: a:1b, extra_body: {reasoning_effort: none}}\n", encoding="utf-8")
    reg = load_registry(cfg)
    assert reg.get("a").extra_body == {"reasoning_effort": "none"}
    with pytest.raises(KeyError, match="Known: a"):
        reg.get("b")
    with pytest.raises(FileNotFoundError):
        load_registry(tmp_path / "missing.yaml")


def test_missing_api_key_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AELAB_TEST_KEY", raising=False)
    with pytest.raises(ModelError, match="AELAB_TEST_KEY is not set"):
        OpenAICompatibleModel(ModelSpec(name="x", model="x", api_key_env="AELAB_TEST_KEY"))


async def test_unreachable_endpoint_becomes_model_error() -> None:
    model = OpenAICompatibleModel(
        ModelSpec(name="x", model="x", base_url="http://127.0.0.1:9/v1", timeout_s=2, max_retries=0)
    )
    with pytest.raises(ModelError):
        await model.complete([{"role": "user", "content": "hi"}], [])
