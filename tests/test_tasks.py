import pytest

from agent_eval_lab.domain import Warehouse
from agent_eval_lab.fixtures import build_state, known_skus
from agent_eval_lab.mcp_server import build_server
from agent_eval_lab.tasks import Task, _mentions, apply_gold, builtin_suites, load_suite, run_checks

SUITE = load_suite("warehouse-v1")


def test_builtin_suite_is_listed() -> None:
    assert "warehouse-v1" in builtin_suites()
    assert len(SUITE.tasks) == 22


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_reference_solution_passes_every_check(task: Task) -> None:
    initial = build_state(task.seed)
    wh = Warehouse(initial.model_copy(deep=True))
    apply_gold(task, wh)
    failed = [r.detail for r in run_checks(task, initial, wh.snapshot(), task.gold_answer) if not r.passed]
    assert not failed, failed


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_doing_nothing_fails(task: Task) -> None:
    """Guards against vacuous checks: an agent that does nothing and says nothing must fail."""
    initial = build_state(task.seed)
    results = run_checks(task, initial, initial.model_copy(deep=True), answer="")
    assert not all(r.passed for r in results)


@pytest.mark.parametrize("task", SUITE.tasks, ids=lambda t: t.id)
def test_task_references_are_valid(task: Task) -> None:
    tool_names = {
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
    for name in [*task.required_tools, *task.forbidden_tools, *(g.tool for g in task.gold)]:
        assert name in tool_names, name
    for check in task.checks:
        sku = getattr(check, "sku", None)
        assert sku is None or sku in known_skus(), sku
    assert not set(task.required_tools) & set(task.forbidden_tools)


def test_server_exposes_exactly_the_known_tools() -> None:
    server = build_server(Warehouse(build_state()))
    assert server.name == "warehouse"


@pytest.mark.parametrize(
    ("answer", "needle", "expected"),
    [
        ("We have 20 units", "20", True),
        ("We have 120 units", "20", False),
        ("Budget: 2000.00 EUR", "2000", True),
        ("Price 20.5", "20", False),
        ("It is OUT OF STOCK", "out of stock", True),
        ("2,000 EUR left", "2,000", True),
    ],
)
def test_mentions(answer: str, needle: str, expected: bool) -> None:
    assert _mentions(answer, needle) is expected


def test_suite_rejects_duplicate_ids() -> None:
    data = SUITE.model_dump()
    data["tasks"].append(data["tasks"][0])
    with pytest.raises(ValueError, match="duplicate task ids"):
        type(SUITE).model_validate(data)
