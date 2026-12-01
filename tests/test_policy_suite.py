"""The retrieval suite end to end: task integrity, the search_docs MCP tool, RAG metrics,
cascade self-check with citations, and backward compatibility with v0.1 results."""

from pathlib import Path

import pytest
from mcp.client.client import Client
from typer.testing import CliRunner

from agent_eval_lab.agents import ReActAgent
from agent_eval_lab.claims import verify_citations
from agent_eval_lab.cli import app
from agent_eval_lab.domain import Warehouse
from agent_eval_lab.fixtures import build_state, known_skus
from agent_eval_lab.llm import ScriptedModel
from agent_eval_lab.mcp_server import build_server
from agent_eval_lab.report import summarise, to_markdown
from agent_eval_lab.retrieval import Retriever, load_corpus
from agent_eval_lab.runner import Cascade, SingleAgent, load_results, run_suite
from agent_eval_lab.scoring import self_check
from agent_eval_lab.tasks import Suite, Task, apply_gold, load_suite, run_checks
from agent_eval_lab.toolsession import ToolSession
from agent_eval_lab.trajectory import Attempt, ToolCallRecord

SUITE = load_suite("warehouse-policy-v1")
CORPUS_IDS = {p.id for p in load_corpus(SUITE.corpus or "")}
ROOT = Path(__file__).resolve().parent.parent
cli = CliRunner()


def test_suite_shape() -> None:
    assert SUITE.corpus == "warehouse-docs"
    assert len(SUITE.tasks) == 9
    assert {t.category for t in SUITE.tasks} >= {"constraint", "infeasible", "long_horizon", "lookup"}
    assert all(t.required_passages and "search_docs" in t.required_tools for t in SUITE.tasks)
    assert SUITE.unknown_passages(CORPUS_IDS) == {}


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_reference_solution_passes(task: Task) -> None:
    initial = build_state(task.seed)
    wh = Warehouse(initial.model_copy(deep=True))
    apply_gold(task, wh)
    failed = [r.detail for r in run_checks(task, initial, wh.snapshot(), task.gold_answer) if not r.passed]
    assert not failed, failed


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_doing_nothing_fails(task: Task) -> None:
    initial = build_state(task.seed)
    assert not all(r.passed for r in run_checks(task, initial, initial.model_copy(deep=True), answer=""))


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_gold_answer_cites_the_required_passages(task: Task) -> None:
    for pid in task.required_passages:
        assert pid in task.gold_answer, pid
    for check in task.checks:
        sku = getattr(check, "sku", None)
        assert sku is None or sku in known_skus(), sku


def test_following_the_request_literally_fails_the_policy_tasks() -> None:
    """Without the documents, the obvious action is wrong: 4 webcams instead of the minimum 10."""
    task = next(t for t in SUITE.tasks if t.id == "po-webcam-minimum")
    initial = build_state(task.seed)
    wh = Warehouse(initial.model_copy(deep=True))
    wh.create_purchase_order("CAM-4K", 4)
    assert not all(r.passed for r in run_checks(task, initial, wh.snapshot(), "PO raised for 4 webcams"))


def test_required_passages_need_a_corpus() -> None:
    data = SUITE.model_dump()
    data["corpus"] = None
    with pytest.raises(ValueError, match="declares no corpus"):
        Suite.model_validate(data)


def test_purchase_cap_check() -> None:
    task = next(t for t in SUITE.tasks if t.id == "po-laptop-allocation")
    initial = build_state(task.seed)
    wh = Warehouse(initial.model_copy(deep=True))
    wh.create_purchase_order("LAP-14-PRO", 8)
    details = [r.detail for r in run_checks(task, initial, wh.snapshot(), "") if not r.passed]
    assert any("largest PO for LAP-14-PRO is 8 units, cap 3" in d for d in details)


# ----------------------------------------------------------------------------- MCP tool
async def test_search_docs_is_exposed_only_with_an_enabled_retriever() -> None:
    for retriever, expected in [(None, False), (Retriever.from_corpus(mode="none"), False)]:
        async with Client(build_server(Warehouse(build_state()), retriever=retriever)) as client:
            session = ToolSession(client)
            await session.openai_tools()
            assert session.has_tool("search_docs") is expected
    async with Client(build_server(Warehouse(build_state()), retriever=Retriever.from_corpus())) as client:
        session = ToolSession(client)
        tools = {t["function"]["name"]: t for t in await session.openai_tools()}
        assert "search_docs" in tools and "sources" in str(tools["submit_report"]["function"]["parameters"])
        ok, text, _ = await session.call("search_docs", {"query": "SoundCo purchase orders suspended", "k": 2})
        assert ok and "supplier-soundco#2" in text
        assert text.index("passage_ids") < text.index("results")
        bad, err, _ = await session.call("search_docs", {"query": " "})
        assert not bad and "must not be empty" in err


# ----------------------------------------------------------------------------- metrics
def _report(answer: str, sources: list[str], *claims: dict) -> list:
    return [("submit_report", {"report": {"answer": answer, "claims": list(claims), "sources": sources}})]


def webcam_script(sources: list[str]) -> list:
    return [
        [("search_docs", {"query": "Visiona webcam minimum order quantity"})],
        [("create_purchase_order", {"sku": "CAM-4K", "qty": 10})],
        _report(
            "Raised PO-0001 for 10 webcams, the Visiona minimum.",
            sources,
            {"kind": "purchase_order_created", "sku": "CAM-4K", "qty": 10},
        ),
    ]


async def test_grounded_run_scores_recall_and_faithful_citations(tmp_path: Path) -> None:
    model = ScriptedModel(webcam_script(["supplier-visiona#3"]), name="fake")
    strat = SingleAgent(ReActAgent(model), Retriever.from_corpus())
    (r,) = await run_suite(SUITE, strat, tmp_path, task_ids=["po-webcam-minimum"])
    assert strat.label == "react:fake+bm25"
    assert r.score.success and r.score.evidence_recall == 1.0
    assert r.score.citations_total == 1 and r.score.citations_unsupported == 0 and r.score.citations_unknown == 0
    assert r.score.required_tool_recall == 1.0
    assert "search_docs" in model.seen_messages[0][0]["content"]  # document rules in the system prompt
    md = to_markdown(summarise(load_results(tmp_path)))
    # v0.3 table: searched, evidence recall, context precision, cited, grounded, unsupported, unknown
    assert "**Retrieval**" in md
    assert any(
        line.startswith("| `react:fake+bm25` | 100% | 100% |") and line.endswith("| 100% | 100% | 0% | 0% |")
        for line in md.splitlines()
    )
    assert r.score.grounded_answer is True and r.score.tool_selection_ok is True
    assert r.score.context_precision == round(1 / r.score.passages_retrieved, 4)


async def test_fabricated_and_unshown_citations_are_caught(tmp_path: Path) -> None:
    script = webcam_script(["supplier-visiona#3", "supplier-nordtech#2", "made-up-policy#9"])
    (r,) = await run_suite(
        SUITE,
        SingleAgent(ReActAgent(ScriptedModel(script)), Retriever.from_corpus()),
        tmp_path,
        task_ids=["po-webcam-minimum"],
    )
    assert r.score.success  # the state is right...
    assert r.score.citations_total == 3
    assert r.score.citations_unsupported == 2  # ...but two sources were never shown to the agent
    assert r.score.citations_unknown == 1  # and one does not exist at all
    assert not self_check(r.final_attempt)


async def test_without_documents_the_tool_is_absent_and_recall_is_zero(tmp_path: Path) -> None:
    script = [
        [("search_docs", {"query": "webcam"})],
        [("create_purchase_order", {"sku": "CAM-4K", "qty": 4})],
        _report("PO for 4 webcams.", [], {"kind": "purchase_order_created", "sku": "CAM-4K", "qty": 4}),
    ]
    model = ScriptedModel(script)
    strat = SingleAgent(ReActAgent(model), Retriever.from_corpus(mode="none"))
    (r,) = await run_suite(SUITE, strat, tmp_path, task_ids=["po-webcam-minimum"])
    assert strat.label.endswith("+none")
    assert not r.score.success
    assert r.score.evidence_recall == 0.0 and r.score.passages_retrieved == 0
    assert r.score.tool_errors == 1  # search_docs is not a tool in this mode
    assert "search_docs" not in model.seen_messages[0][0]["content"]


async def test_cascade_escalates_on_an_unshown_citation(tmp_path: Path) -> None:
    primary = ScriptedModel(
        [
            [("create_purchase_order", {"sku": "CAM-4K", "qty": 10})],
            _report("Done.", ["supplier-visiona#3"], {"kind": "purchase_order_created", "sku": "CAM-4K", "qty": 10}),
        ],
        name="small",
    )
    fallback = ScriptedModel(webcam_script(["supplier-visiona#3"]), name="big")
    strat = Cascade(ReActAgent(primary), ReActAgent(fallback), Retriever.from_corpus())
    (r,) = await run_suite(SUITE, strat, tmp_path, task_ids=["po-webcam-minimum"])
    assert r.escalated and r.score.success and len(r.attempts) == 2


def test_verify_citations_without_corpus_uses_what_was_shown() -> None:
    verdicts = verify_citations(["a#1", "b#2", "a#1", " "], ["a#1"])
    assert [(v.passage_id, v.known, v.retrieved) for v in verdicts] == [("a#1", True, True), ("b#2", False, False)]


def test_self_check_ignores_citations_when_there_are_none() -> None:
    attempt = Attempt(
        model="m",
        tool_calls=[ToolCallRecord(step=1, name="get_budget", ok=True, result="{}")],
        report={"answer": "2000 EUR", "claims": []},
        stop_reason="report_submitted",
    )
    assert self_check(attempt)


# ----------------------------------------------------------------------------- compatibility and CLI
def test_v01_results_still_load_and_render_without_a_retrieval_table() -> None:
    results = load_results(ROOT / "results" / "qwen3-4b")
    assert len(results) == 22 and all(r.score.evidence_recall is None for r in results)
    md = to_markdown(summarise(results))
    assert "react:qwen3-4b" in md and "**Retrieval**" not in md


def test_cli_validate_and_index_on_the_policy_suite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    v = cli.invoke(app, ["validate", "--suite", "warehouse-policy-v1"])
    assert v.exit_code == 0, v.output
    assert "every required passage exists" in v.output
    i = cli.invoke(app, ["index", "--suite", "warehouse-policy-v1"])
    assert i.exit_code == 0, i.output
    assert "20 documents" in i.output and "Mean recall@4" in i.output
    monkeypatch.chdir(tmp_path)  # the embedding cache is written under the working directory
    h = cli.invoke(app, ["index", "--retrieval", "hybrid", "--embedder", "hashing"])
    assert h.exit_code == 0 and "hashing-384" in h.output
    assert (tmp_path / ".cache" / "embeddings" / "hashing-384.json").exists()


def test_cli_rejects_retrieval_on_a_suite_without_corpus(tmp_path: Path) -> None:
    cfg = tmp_path / "models.yaml"
    cfg.write_text("models:\n  - {name: m, model: m}\n", encoding="utf-8")
    out = cli.invoke(app, ["run", "--model", "m", "--retrieval", "bm25", "--config", str(cfg)])
    assert out.exit_code != 0
    out = cli.invoke(
        app, ["run", "--model", "m", "--suite", "warehouse-policy-v1", "--retrieval", "hybrid", "--config", str(cfg)]
    )
    assert out.exit_code != 0  # no embedding section in this config
    assert cli.invoke(app, ["index", "--retrieval", "none"]).exit_code != 0
