"""MCP server exposing the warehouse to agents.

The same server is used in two ways:
- in-process, one instance per evaluation run, so each run has an isolated state that the
  scorer can inspect afterwards (``build_server``);
- over stdio, so any MCP client (Claude Desktop, an IDE, another agent) can use it
  (``aelab serve``).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ParamSpec, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations

from agent_eval_lab.claims import Report
from agent_eval_lab.domain import DomainError, OrderLine, OrderStatus, Warehouse

if TYPE_CHECKING:
    from agent_eval_lab.retrieval import Retriever

P = ParamSpec("P")
T = TypeVar("T")

INSTRUCTIONS = (
    "Warehouse operations for an electronics retailer. Look things up before changing them. "
    "Orders reserve stock atomically. Purchase orders spend from a fixed budget. "
    "When the task is done, call submit_report exactly once with your answer and one claim "
    "per state change you made."
)

READ_ONLY = ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False)
WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
DESTRUCTIVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)


class ReportBox:
    """Holds the agent's final report for the current run."""

    def __init__(self) -> None:
        self.report: Report | None = None
        self.submissions = 0


DOCS_INSTRUCTIONS = (
    " Company policies (supplier contracts, shipping, cancellation and returns rules, customer notes) "
    "are in documents searchable with search_docs. Check them before acting, and cite the passage ids "
    "you relied on in the report's sources."
)


def build_server(warehouse: Warehouse, box: ReportBox | None = None, retriever: Retriever | None = None) -> MCPServer:
    """One warehouse server. With an enabled ``retriever``, it also exposes ``search_docs``."""
    box = box if box is not None else ReportBox()
    docs = retriever is not None and retriever.enabled
    server = MCPServer("warehouse", instructions=INSTRUCTIONS + (DOCS_INSTRUCTIONS if docs else ""), version="1.0.0")

    def guard(fn: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
        try:
            return fn(*args, **kwargs)
        except DomainError as exc:
            raise ToolError(str(exc)) from exc

    @server.tool(annotations=READ_ONLY)
    def search_products(query: str = "", category: str | None = None) -> dict[str, Any]:
        """Keyword search over product names, SKUs and categories (computers, displays, accessories,
        audio, video), optionally filtered by category. Returns sku, name, price and stock, and says
        whether every keyword matched ("all_terms"), only some ("partial") or none."""
        return guard(warehouse.search_products, query, category)

    @server.tool(annotations=READ_ONLY)
    def get_product(sku: str) -> dict[str, Any]:
        """Full details for one SKU: price, unit cost, stock, reorder point, supplier."""
        return guard(warehouse.get_product, sku)

    @server.tool(annotations=READ_ONLY)
    def list_low_stock() -> list[dict[str, Any]]:
        """Products whose stock is below their reorder point."""
        return guard(warehouse.list_low_stock)

    @server.tool(annotations=READ_ONLY)
    def list_orders(status: OrderStatus | None = None, customer: str | None = None) -> list[dict[str, Any]]:
        """List orders, optionally filtered by status (reserved, shipped, cancelled) and customer."""
        return guard(warehouse.list_orders, status, customer)

    @server.tool(annotations=READ_ONLY)
    def get_budget() -> dict[str, float]:
        """Remaining purchase budget in EUR."""
        return guard(warehouse.get_budget)

    @server.tool(annotations=WRITE)
    def create_order(customer: str, lines: list[OrderLine]) -> dict[str, Any]:
        """Create a customer order and reserve stock for every line. Atomic: if any line lacks
        stock, nothing is reserved and an error explains why."""
        return guard(warehouse.create_order, customer, lines)

    @server.tool(annotations=DESTRUCTIVE)
    def cancel_order(order_id: str) -> dict[str, Any]:
        """Cancel a reserved order and release its stock. Shipped orders cannot be cancelled."""
        return guard(warehouse.cancel_order, order_id)

    @server.tool(annotations=WRITE)
    def ship_order(order_id: str) -> dict[str, Any]:
        """Mark a reserved order as shipped."""
        return guard(warehouse.ship_order, order_id)

    @server.tool(annotations=WRITE)
    def create_purchase_order(sku: str, qty: int) -> dict[str, Any]:
        """Order qty units of a SKU from its supplier. Costs unit_cost x qty from the purchase
        budget, and fails without spending anything if the budget is too small."""
        return guard(warehouse.create_purchase_order, sku, qty)

    if docs:
        assert retriever is not None
        _add_search_docs(server, retriever)

    @server.tool(annotations=WRITE)
    def submit_report(report: Report) -> str:
        """Finish the task. Call exactly once, at the end, with your answer and one claim per
        state change you actually made (empty claims if you changed nothing)."""
        box.submissions += 1
        box.report = report
        return "Report received. The task is finished."

    return server


def _add_search_docs(server: MCPServer, retriever: Retriever) -> None:
    from agent_eval_lab.retrieval import search_payload

    @server.tool(annotations=READ_ONLY)
    async def search_docs(query: str, k: int = 4) -> dict[str, Any]:
        """Search company documents: supplier contracts (pack sizes, minimum orders, allocation caps,
        suspensions), shipping, cancellation and returns policies, customer notes. Returns the k best
        passages (1 to 8, default 4) with their ids. Archived documents are marked SUPERSEDED.
        Cite the ids you rely on in the report's sources."""
        if not query.strip():
            raise ToolError("query must not be empty.")
        hits = await retriever.search(query, max(1, min(8, k)))
        return search_payload(retriever, hits)


def main(retriever: Retriever | None = None) -> None:
    """Entry point for ``aelab serve``: the default catalog over stdio, optionally with search_docs."""
    from agent_eval_lab.fixtures import build_state

    build_server(Warehouse(build_state()), retriever=retriever).run("stdio")
