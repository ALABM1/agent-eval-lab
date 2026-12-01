"""v0.3 agentic strategies: retrieve-then-act (forced search) and act-verify (verifier + one retry),
with scripted models only, so they run in CI without a GPU."""

from pathlib import Path

from agent_eval_lab.agents import ReActAgent, RetrieveThenActAgent, describe_actions, parse_verdict
from agent_eval_lab.llm import ScriptedModel
from agent_eval_lab.report import summarise
from agent_eval_lab.retrieval import Retriever, load_corpus
from agent_eval_lab.runner import ActVerify, SingleAgent, load_results, run_suite
from agent_eval_lab.tasks import Suite, load_suite
from agent_eval_lab.trajectory import Attempt, ToolCallRecord

POLICY = load_suite("warehouse-policy-v1")
WEBCAM = next(t for t in POLICY.tasks if t.id == "po-webcam-minimum")
ONE = Suite(name=POLICY.name, version=POLICY.version, corpus=POLICY.corpus, tasks=[WEBCAM])


def _retriever() -> Retriever:
    return Retriever(load_corpus("warehouse-docs"), "bm25", corpus="warehouse-docs")


def _report(qty: int, cite: bool = True) -> dict[str, object]:
    """A report; ``cite`` only when the agent actually searched (otherwise self_check rejects it)."""
    return {
        "report": {
            "answer": f"Raised a purchase order for {qty} CAM-4K.",
            "claims": [{"kind": "purchase_order_created", "sku": "CAM-4K", "qty": qty}],
            "sources": ["supplier-visiona#3"] if cite else [],
        }
    }


def _po(qty: int) -> list[tuple[str, dict[str, object] | str]]:
    return [("create_purchase_order", {"sku": "CAM-4K", "qty": qty})]


async def test_retrieve_then_act_searches_before_the_first_model_turn(tmp_path: Path) -> None:
    model = ScriptedModel([_po(10), [("submit_report", _report(10))]], name="m")
    strat = SingleAgent(RetrieveThenActAgent(model), _retriever())
    (res,) = await run_suite(ONE, strat, tmp_path)
    first = res.final_attempt.tool_calls[0]
    assert first.name == "search_docs" and first.step == 0 and first.ok
    assert "supplier-visiona#3" in first.result
    assert res.score.evidence_recall == 1.0 and res.score.success
    # the model saw the forced search result before its first decision
    assert any(
        m.get("role") == "tool" and "supplier-visiona#3" in str(m.get("content")) for m in model.seen_messages[0]
    )


async def test_retrieve_then_act_without_docs_is_plain_react(tmp_path: Path) -> None:
    v1 = load_suite("warehouse-v1")
    task = v1.tasks[0]
    model = ScriptedModel(["nothing to do"], name="m")
    (res,) = await run_suite(
        Suite(name=v1.name, version=v1.version, tasks=[task]), SingleAgent(RetrieveThenActAgent(model)), tmp_path
    )
    assert not any(c.name == "search_docs" for c in res.final_attempt.tool_calls)


async def test_act_verify_accepts_a_compliant_attempt_without_retry(tmp_path: Path) -> None:
    actor = ScriptedModel([_po(10), [("submit_report", _report(10, cite=False))]], name="actor")
    judge = ScriptedModel(['{"compliant": true, "critique": ""}'], name="judge")
    (res,) = await run_suite(ONE, ActVerify(ReActAgent(actor), judge, _retriever()), tmp_path)
    assert res.score.success and not res.escalated and len(res.attempts) == 1
    assert res.overhead_usage.model_calls == 1
    # the verifier's own search is not part of the scored trajectory
    assert not any(c.name == "search_docs" for c in res.final_attempt.tool_calls)


async def test_act_verify_retries_once_with_the_critique(tmp_path: Path) -> None:
    actor = ScriptedModel(
        [_po(4), [("submit_report", _report(4, cite=False))], _po(10), [("submit_report", _report(10, cite=False))]],
        name="actor",
    )
    judge = ScriptedModel(
        ['{"compliant": false, "critique": "Visiona requires at least 10 webcams per order (supplier-visiona#3)."}'],
        name="judge",
    )
    strat = ActVerify(ReActAgent(actor), judge, _retriever())
    (res,) = await run_suite(ONE, strat, tmp_path)
    assert res.escalated and len(res.attempts) == 2 and res.score.success
    retry_prompt = actor.seen_messages[2][1]["content"]
    assert "reviewer" in retry_prompt and "at least 10 webcams" in retry_prompt
    assert strat.label == "act-verify:actor+bm25"
    (loaded,) = load_results(tmp_path)
    assert loaded.notes and "compliant=False" in loaded.notes[0]
    assert summarise([loaded])[0].mean_tokens == sum(a.usage.total_tokens for a in loaded.attempts) + 15


async def test_act_verify_ignores_an_unparseable_verifier(tmp_path: Path) -> None:
    actor = ScriptedModel([_po(10), [("submit_report", _report(10, cite=False))]], name="actor")
    judge = ScriptedModel(["looks fine to me"], name="judge")
    (res,) = await run_suite(ONE, ActVerify(ReActAgent(actor), judge, _retriever()), tmp_path)
    assert not res.escalated and "compliant=None" in res.notes[0]


def test_parse_verdict_and_describe_actions() -> None:
    assert parse_verdict('Sure: {"compliant": false, "critique": "too few"}') == (False, "too few")
    assert parse_verdict('{"compliant": "yes"}') is None
    assert parse_verdict("no json") is None
    a = Attempt(
        model="m",
        final_text="done",
        tool_calls=[
            ToolCallRecord(step=1, name="get_product", args={"sku": "CAM-4K"}, ok=True, result="{}"),
            ToolCallRecord(
                step=2, name="create_purchase_order", args={"sku": "CAM-4K", "qty": 4}, ok=True, result="{}"
            ),
            ToolCallRecord(step=3, name="create_purchase_order", args={"sku": "X", "qty": 1}, ok=False, result="err"),
        ],
    )
    text = describe_actions(a)
    assert (
        'create_purchase_order({"qty": 4, "sku": "CAM-4K"})' in text and "get_product" not in text and '"X"' not in text
    )
