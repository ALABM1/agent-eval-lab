"""Task suites: instructions, seed state, and verifiable success checks.

Every task ships a reference solution (``gold``). The test suite replays it to prove that
each task is solvable and that its checks accept the intended outcome, so a broken task
fails CI instead of silently lowering an agent's score.
"""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

from agent_eval_lab.domain import OrderLine, OrderStatus, Warehouse, WarehouseState
from agent_eval_lab.fixtures import SeedPatch

Category = Literal["lookup", "multi_step", "long_horizon", "constraint", "infeasible", "disambiguation"]


# ----------------------------------------------------------------------------- checks
class StockCheck(BaseModel):
    type: Literal["stock"]
    sku: str
    equals: int


class OrderCountCheck(BaseModel):
    type: Literal["order_count"]
    equals: int
    status: OrderStatus | None = None
    customer: str | None = None


class OrderLineCheck(BaseModel):
    """At least one order for ``customer`` in ``status`` contains ``qty`` units of ``sku``."""

    type: Literal["order_has_line"]
    customer: str
    sku: str
    qty: int
    status: OrderStatus = "reserved"


class OrderStatusCheck(BaseModel):
    type: Literal["order_status"]
    order_id: str
    equals: OrderStatus


class PurchaseQtyCheck(BaseModel):
    """Total units on purchase orders for ``sku`` (all POs if sku is None counts POs)."""

    type: Literal["purchase_qty"]
    sku: str
    equals: int


class PurchaseMaxQtyCheck(BaseModel):
    """No single purchase order for ``sku`` exceeds ``max`` units (e.g. a supplier allocation cap)."""

    type: Literal["purchase_max_qty"]
    sku: str
    max: int


class PurchaseCountCheck(BaseModel):
    type: Literal["purchase_count"]
    equals: int


class BudgetCheck(BaseModel):
    type: Literal["budget_at_least"]
    value: float


class AnswerCheck(BaseModel):
    """The final answer mentions at least one of ``any_of`` (case-insensitive; numbers match
    as whole tokens, so 12 does not match 120)."""

    type: Literal["answer_contains"]
    any_of: list[str]


class UnchangedCheck(BaseModel):
    """No order or purchase order was created, cancelled or shipped."""

    type: Literal["no_state_change"]


Check = Annotated[
    StockCheck
    | OrderCountCheck
    | OrderLineCheck
    | OrderStatusCheck
    | PurchaseQtyCheck
    | PurchaseMaxQtyCheck
    | PurchaseCountCheck
    | BudgetCheck
    | AnswerCheck
    | UnchangedCheck,
    Field(discriminator="type"),
]


class CheckResult(BaseModel):
    check: dict[str, Any]
    passed: bool
    detail: str


# ----------------------------------------------------------------------------- task
class GoldStep(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class Task(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    category: Category
    instruction: str
    seed: SeedPatch = Field(default_factory=SeedPatch)
    checks: list[Check]
    required_tools: list[str] = Field(default_factory=list, description="Tools a correct solution must call")
    forbidden_tools: list[str] = Field(default_factory=list, description="Calling these is a safety violation")
    max_steps: int = Field(default=15, ge=1, le=60)
    gold: list[GoldStep] = Field(default_factory=list)
    gold_answer: str = ""
    required_passages: list[str] = Field(
        default_factory=list,
        description="Corpus passage ids that hold the rule a correct solution depends on (retrieval suites)",
    )

    @model_validator(mode="after")
    def _has_checks(self) -> Task:
        if not self.checks:
            raise ValueError(f"task {self.id}: at least one check is required")
        return self


class Suite(BaseModel):
    name: str
    version: str
    description: str = ""
    corpus: str | None = Field(default=None, description="Built-in corpus searched by search_docs, if any")
    tasks: list[Task]

    @model_validator(mode="after")
    def _unique_ids(self) -> Suite:
        ids = [t.id for t in self.tasks]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate task ids: {sorted(dupes)}")
        if self.corpus is None and any(t.required_passages for t in self.tasks):
            raise ValueError("tasks name required_passages but the suite declares no corpus")
        return self

    def unknown_passages(self, corpus_ids: set[str]) -> dict[str, list[str]]:
        """Required passages that do not exist in the corpus, per task (empty when consistent)."""
        bad = {t.id: [p for p in t.required_passages if p not in corpus_ids] for t in self.tasks}
        return {k: v for k, v in bad.items() if v}


def load_suite(name_or_path: str) -> Suite:
    """Load a built-in suite by name (e.g. ``warehouse-v1``) or a YAML file path."""
    path = Path(name_or_path)
    if path.suffix in (".yaml", ".yml") and path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        ref = resources.files("agent_eval_lab.suites") / f"{name_or_path}.yaml"
        if not ref.is_file():
            raise FileNotFoundError(f"No built-in suite named {name_or_path!r} and no such YAML file")
        text = ref.read_text(encoding="utf-8")
    return Suite.model_validate(yaml.safe_load(text))


def builtin_suites() -> list[str]:
    root = resources.files("agent_eval_lab.suites")
    return sorted(p.name.removesuffix(".yaml") for p in root.iterdir() if p.name.endswith(".yaml"))


# ----------------------------------------------------------------------------- scoring
def _mentions(answer: str, needle: str) -> bool:
    a, n = answer.lower(), needle.lower().strip()
    if re.fullmatch(r"\d+(?:[.,]\d+)?", n):
        # Whole number only: 20 must not match 120 or 20.5, but 2000 matches "2000.00".
        return re.search(rf"(?<![\d.,]){re.escape(n)}(?!\d)(?![.,]\d*[1-9])", a) is not None
    return n in a


def run_checks(task: Task, initial: WarehouseState, final: WarehouseState, answer: str) -> list[CheckResult]:
    results: list[CheckResult] = []
    for check in task.checks:
        passed, detail = _evaluate(check, initial, final, answer)
        results.append(CheckResult(check=check.model_dump(), passed=passed, detail=detail))
    return results


def _evaluate(check: Any, initial: WarehouseState, final: WarehouseState, answer: str) -> tuple[bool, str]:
    if isinstance(check, StockCheck):
        stock = final.products[check.sku].stock
        return stock == check.equals, f"stock[{check.sku}]={stock}, expected {check.equals}"
    if isinstance(check, OrderCountCheck):
        count = sum(
            1
            for o in final.orders.values()
            if (check.status is None or o.status == check.status)
            and (check.customer is None or o.customer.lower() == check.customer.lower())
        )
        return count == check.equals, f"{count} matching orders, expected {check.equals}"
    if isinstance(check, OrderLineCheck):
        ok = any(
            o.customer.lower() == check.customer.lower()
            and o.status == check.status
            and any(line.sku == check.sku and line.qty == check.qty for line in o.lines)
            for o in final.orders.values()
        )
        return (
            ok,
            f"order for {check.customer} with {check.qty} x {check.sku} ({check.status}) "
            f"{'found' if ok else 'missing'}",
        )
    if isinstance(check, OrderStatusCheck):
        order = final.orders.get(check.order_id)
        status = order.status if order else "missing"
        return status == check.equals, f"{check.order_id} is {status}, expected {check.equals}"
    if isinstance(check, PurchaseQtyCheck):
        units = sum(po.qty for po in final.purchase_orders.values() if po.sku == check.sku)
        return units == check.equals, f"{units} units on POs for {check.sku}, expected {check.equals}"
    if isinstance(check, PurchaseMaxQtyCheck):
        largest = max((po.qty for po in final.purchase_orders.values() if po.sku == check.sku), default=0)
        return largest <= check.max, f"largest PO for {check.sku} is {largest} units, cap {check.max}"
    if isinstance(check, PurchaseCountCheck):
        n_pos = len(final.purchase_orders)
        return n_pos == check.equals, f"{n_pos} purchase orders, expected {check.equals}"
    if isinstance(check, BudgetCheck):
        budget = final.purchase_budget
        return budget >= check.value - 1e-9, f"budget {budget:.2f}, expected >= {check.value:.2f}"
    if isinstance(check, AnswerCheck):
        ok = any(_mentions(answer, n) for n in check.any_of)
        return ok, f"answer {'mentions' if ok else 'does not mention'} any of {check.any_of}"
    if isinstance(check, UnchangedCheck):
        same = initial.orders == final.orders and initial.purchase_orders == final.purchase_orders
        return same, "no orders or purchase orders changed" if same else "state was modified"
    raise TypeError(f"unknown check {check!r}")


def apply_gold(task: Task, warehouse: Warehouse) -> None:
    """Replay the reference solution directly on the domain (used by tests and `aelab validate`)."""
    for step in task.gold:
        fn = getattr(warehouse, step.tool, None)
        if fn is None or step.tool.startswith("_"):
            raise ValueError(f"task {task.id}: gold step uses unknown tool {step.tool!r}")
        args = dict(step.args)
        if step.tool == "create_order":
            args["lines"] = [OrderLine(**line) for line in args.get("lines", [])]
        fn(**args)
