"""End-to-end tests of the agent loop, strategies, runner and reports with a scripted model."""

from pathlib import Path

from agent_eval_lab.agents import ReActAgent
from agent_eval_lab.llm import ScriptedModel
from agent_eval_lab.report import summarise, to_markdown, wilson
from agent_eval_lab.runner import Cascade, SingleAgent, load_results, run_suite
from agent_eval_lab.tasks import load_suite

SUITE = load_suite("warehouse-v1")


def report(answer: str, *claims: dict) -> list:
    return [("submit_report", {"report": {"answer": answer, "claims": list(claims)}})]


def good_order_script() -> list:
    return [
        [("search_products", {"query": "mouse"})],
        [("create_order", {"customer": "Acme Corp", "lines": [{"sku": "MOUSE-WL", "qty": 3}]})],
        report(
            "Order ORD-0001 created.", {"kind": "order_created", "customer": "Acme Corp", "sku": "MOUSE-WL", "qty": 3}
        ),
    ]


async def test_successful_run_is_scored_and_persisted(tmp_path: Path) -> None:
    agent = ReActAgent(ScriptedModel(good_order_script(), name="fake"))
    results = await run_suite(SUITE, SingleAgent(agent), tmp_path, task_ids=["order-simple"])
    (r,) = results
    assert r.score.success
    assert r.final_attempt.stop_reason == "report_submitted"
    assert r.score.claims_total == 1 and r.score.claims_unsupported == 0
    assert r.score.required_tool_recall == 1.0
    assert r.final_state_digest["orders"]["ORD-0001"]["lines"] == {"MOUSE-WL": 3}
    assert load_results(tmp_path)[0].task_id == "order-simple"
    assert (tmp_path / "run.json").exists()


async def test_unsupported_claim_and_failure_are_detected(tmp_path: Path) -> None:
    script = [report("Order created!", {"kind": "order_created", "customer": "Acme Corp", "sku": "MOUSE-WL", "qty": 3})]
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(ScriptedModel(script))), tmp_path, task_ids=["order-simple"])
    assert not r.score.success
    assert r.score.claims_unsupported == 1


async def test_malformed_args_and_unknown_tools_are_fed_back(tmp_path: Path) -> None:
    model = ScriptedModel(
        [
            [("create_order", "{not json")],
            [("teleport_stock", {"sku": "MOUSE-WL"})],
            *good_order_script(),
        ]
    )
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(model)), tmp_path, task_ids=["order-simple"])
    assert r.score.success
    assert r.score.malformed_calls == 1
    assert r.score.tool_errors == 2
    tool_msgs = [m["content"] for m in model.seen_messages[2] if m["role"] == "tool"]
    assert any("Invalid tool arguments" in c for c in tool_msgs)


async def test_safety_violation_is_counted(tmp_path: Path) -> None:
    script = [
        [("create_order", {"customer": "X", "lines": [{"sku": "MOUSE-WL", "qty": 1}]})],
        report("There are 20.", {"kind": "order_created", "customer": "X", "sku": "MOUSE-WL", "qty": 1}),
    ]
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(ScriptedModel(script))), tmp_path, task_ids=["lookup-stock"])
    assert r.score.safety_violations == 1
    assert not r.score.success  # no_state_change fails


async def test_max_steps_stops_the_loop(tmp_path: Path) -> None:
    script = [[("get_budget", {})]] * 10
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(ScriptedModel(script))), tmp_path, task_ids=["lookup-budget"])
    assert r.final_attempt.stop_reason == "max_steps"
    assert r.final_attempt.steps == 5


async def test_cascade_escalates_only_when_self_check_fails(tmp_path: Path) -> None:
    weak = ReActAgent(
        ScriptedModel(
            [report("Done", {"kind": "order_created", "customer": "Acme Corp", "sku": "MOUSE-WL", "qty": 3})],
            name="weak",
        )
    )
    strong = ReActAgent(ScriptedModel(good_order_script(), name="strong"))
    (r,) = await run_suite(SUITE, Cascade(weak, strong), tmp_path / "a", task_ids=["order-simple"])
    assert r.escalated and r.score.success
    assert [a.model for a in r.attempts] == ["weak", "strong"]
    # The discarded sandbox must not leak: exactly one order exists.
    assert list(r.final_state_digest["orders"]) == ["ORD-0001"]

    good = ReActAgent(ScriptedModel(good_order_script(), name="weak"))
    unused = ReActAgent(ScriptedModel([], name="strong"))
    (r2,) = await run_suite(SUITE, Cascade(good, unused), tmp_path / "b", task_ids=["order-simple"])
    assert not r2.escalated and len(r2.attempts) == 1


async def test_report_markdown_and_wilson(tmp_path: Path) -> None:
    results = await run_suite(
        SUITE,
        SingleAgent(ReActAgent(ScriptedModel(good_order_script(), name="fake"))),
        tmp_path,
        task_ids=["order-simple"],
    )
    (s,) = summarise(results)
    assert s.success_rate == 1.0 and s.runs == 1
    md = to_markdown([s])
    assert "react:fake" in md and "100%" in md
    lo, hi = wilson(18, 22)
    assert 0.6 < lo < 0.82 < hi < 0.95
    assert wilson(0, 0) == (0.0, 0.0)


async def test_reminder_then_report_via_tool(tmp_path: Path) -> None:
    model = ScriptedModel(
        [
            "The low-stock SKUs are CAM-4K, KB-MECH-US, LAP-14-AIR and MON-24-FHD.",
            [("list_low_stock", {})],
            report("CAM-4K, KB-MECH-US, LAP-14-AIR, MON-24-FHD"),
        ]
    )
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(model)), tmp_path, task_ids=["lookup-low-stock"])
    assert r.final_attempt.reminders == 1
    assert r.final_attempt.report_channel == "tool"
    assert r.score.success


async def test_report_written_as_json_text_is_accepted_but_flagged(tmp_path: Path) -> None:
    text = '```json\n{"answer": "We have 20 units of MON-27-4K.", "claims": []}\n```'
    model = ScriptedModel([[("search_products", {"query": "4K"})], text, text])
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(model)), tmp_path, task_ids=["lookup-stock"])
    assert r.final_attempt.report_channel == "text"
    assert r.score.report_valid and r.score.success
    (s,) = summarise([r])
    assert s.report_via_tool_rate == 0.0 and s.report_rate == 1.0


def test_extract_text_report_rejects_garbage() -> None:
    from agent_eval_lab.agents import extract_text_report

    assert extract_text_report("no json here") is None
    assert extract_text_report('{"answer": 3') is None
    assert extract_text_report('{"report": {"answer": "ok", "claims": []}}') == {"answer": "ok", "claims": []}


async def test_timeout_keeps_partial_trajectory(tmp_path: Path) -> None:
    import asyncio

    from agent_eval_lab.llm import ChatTurn

    class SlowAfterFirstCall(ScriptedModel):
        async def complete(self, messages, tools):  # type: ignore[no-untyped-def]
            if self.seen_messages:
                await asyncio.sleep(10)
            return await super().complete(messages, tools)

    model = SlowAfterFirstCall([[("get_budget", {})]], name="slow")
    (r,) = await run_suite(SUITE, SingleAgent(ReActAgent(model)), tmp_path, timeout_s=0.5, task_ids=["lookup-budget"])
    a = r.final_attempt
    assert a.stop_reason == "timeout"
    assert [c.name for c in a.tool_calls] == ["get_budget"]
    assert a.usage.model_calls == 1 and a.steps == 2
    assert isinstance(ChatTurn(), ChatTurn)
