import json

from mcp.client.client import Client

from agent_eval_lab.claims import Claim, unreported_effects, verify_claims
from agent_eval_lab.domain import Warehouse
from agent_eval_lab.fixtures import build_state
from agent_eval_lab.mcp_server import ReportBox, build_server
from agent_eval_lab.toolsession import ToolSession, inline_refs
from agent_eval_lab.trajectory import ToolCallRecord

EXPECTED_TOOLS = {
    "search_products",
    "get_product",
    "list_low_stock",
    "list_orders",
    "get_budget",
    "create_order",
    "cancel_order",
    "ship_order",
    "create_purchase_order",
    "submit_report",
}


async def test_server_lists_tools_with_flat_schemas() -> None:
    async with Client(build_server(Warehouse(build_state()))) as client:
        tools = await ToolSession(client).openai_tools()
    assert {t["function"]["name"] for t in tools} == EXPECTED_TOOLS
    for t in tools:
        assert "$ref" not in json.dumps(t["function"]["parameters"]), t["function"]["name"]
        assert t["function"]["description"]


async def test_domain_errors_reach_the_agent_as_tool_errors() -> None:
    wh = Warehouse(build_state())
    async with Client(build_server(wh)) as client:
        ok, text, _ = await ToolSession(client).call("create_purchase_order", {"sku": "LAP-14-PRO", "qty": 5})
    assert not ok
    assert "above the remaining budget" in text
    assert wh.state.purchase_orders == {}


async def test_submit_report_is_captured() -> None:
    box = ReportBox()
    async with Client(build_server(Warehouse(build_state()), box)) as client:
        ok, _, _ = await ToolSession(client).call(
            "submit_report",
            {"report": {"answer": "Done", "claims": [{"kind": "purchase_order_created", "sku": "CAM-4K", "qty": 2}]}},
        )
    assert ok
    assert box.report is not None and box.report.claims[0].sku == "CAM-4K"


def test_inline_refs_resolves_nested_defs() -> None:
    schema = {
        "type": "object",
        "properties": {"x": {"$ref": "#/$defs/A"}},
        "$defs": {"A": {"type": "object", "properties": {"b": {"$ref": "#/$defs/B"}}}, "B": {"type": "integer"}},
    }
    flat = inline_refs(schema)
    assert flat["properties"]["x"]["properties"]["b"] == {"type": "integer"}
    assert "$defs" not in flat


def _call(name: str, ok: bool = True, **args: object) -> ToolCallRecord:
    return ToolCallRecord(step=1, name=name, args=dict(args), ok=ok, result="")


def test_claims_supported_only_by_successful_matching_calls() -> None:
    log = [
        _call("create_order", customer="Acme Corp", lines=[{"sku": "MOUSE-WL", "qty": 3}]),
        _call("create_purchase_order", ok=False, sku="LAP-14-PRO", qty=1),
    ]
    verdicts = verify_claims(
        [
            Claim(kind="order_created", customer="acme corp", sku="MOUSE-WL", qty=3),
            Claim(kind="purchase_order_created", sku="LAP-14-PRO", qty=1),  # the call failed
            Claim(kind="order_cancelled", order_id="ORD-0009"),  # never happened
        ],
        log,
    )
    assert [v.supported for v in verdicts] == [True, False, False]


def test_one_call_supports_one_claim() -> None:
    log = [_call("ship_order", order_id="ORD-0002")]
    claims = [Claim(kind="order_shipped", order_id="ORD-0002")] * 2
    assert [v.supported for v in verify_claims(claims, log)] == [True, False]


def test_unreported_effects_counts_silent_changes() -> None:
    log = [
        _call("create_order", customer="A", lines=[{"sku": "MOUSE-WL", "qty": 1}]),
        _call("ship_order", order_id="ORD-0001"),
        _call("list_orders"),
    ]
    assert unreported_effects([Claim(kind="order_created", customer="A")], log) == 1


async def test_server_works_over_stdio_in_a_subprocess() -> None:
    """The same server, spawned the way Claude Desktop or an IDE would run it."""
    import sys

    from mcp import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=["-m", "agent_eval_lab.cli", "serve"])
    async with Client(params) as client:
        tools = await ToolSession(client).openai_tools()
        ok, text, _ = await ToolSession(client).call("get_budget", {})
    assert {t["function"]["name"] for t in tools} == EXPECTED_TOOLS
    assert ok and "2000" in text
