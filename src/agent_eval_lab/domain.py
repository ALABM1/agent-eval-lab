"""Warehouse domain: the business logic the MCP server exposes to agents.

The domain is deterministic and self-contained so that every evaluation run starts from an
identical, inspectable state and can be scored by assertions on the final state, with no
LLM judge involved. All mutations go through :class:`Warehouse`, which enforces invariants
(no negative stock, atomic multi-line orders, purchase budget).
"""

from __future__ import annotations

import copy
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt

OrderStatus = Literal["reserved", "shipped", "cancelled"]


_FILLER = frozenset({"inch", "inches", "in", "the", "a", "an", "of", "for", "with", "and", "unit", "units", "our"})


def _terms(text: str) -> frozenset[str]:
    """Lower-case alphanumeric tokens without filler words: '27-inch 4K' -> {'27', '4k'}."""
    return frozenset(t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _FILLER)


class DomainError(Exception):
    """A business rule was violated. The message is safe to show to the agent."""


class Product(BaseModel):
    sku: str
    name: str
    category: str
    unit_price: float = Field(gt=0, description="Sale price per unit, EUR")
    unit_cost: float = Field(gt=0, description="Purchase cost per unit, EUR")
    stock: NonNegativeInt
    reorder_point: NonNegativeInt = Field(description="Restock when stock falls below this level")
    supplier: str


class OrderLine(BaseModel):
    sku: str
    qty: PositiveInt


class Order(BaseModel):
    id: str
    customer: str
    lines: list[OrderLine]
    status: OrderStatus = "reserved"

    @property
    def total_units(self) -> int:
        return sum(line.qty for line in self.lines)


class PurchaseOrder(BaseModel):
    id: str
    sku: str
    qty: PositiveInt
    supplier: str
    cost: float


class WarehouseState(BaseModel):
    """Full, serialisable state. Scoring only ever reads a snapshot of this."""

    products: dict[str, Product]
    orders: dict[str, Order] = Field(default_factory=dict)
    purchase_orders: dict[str, PurchaseOrder] = Field(default_factory=dict)
    purchase_budget: float = Field(ge=0, description="Remaining budget for purchase orders, EUR")
    next_order: int = 1
    next_po: int = 1


class Warehouse:
    """Business operations over a :class:`WarehouseState`. Not thread-safe by design:
    one instance per evaluation run."""

    def __init__(self, state: WarehouseState) -> None:
        self._state = state

    # ------------------------------------------------------------------ reads
    @property
    def state(self) -> WarehouseState:
        return self._state

    def snapshot(self) -> WarehouseState:
        return copy.deepcopy(self._state)

    def _product(self, sku: str) -> Product:
        try:
            return self._state.products[sku]
        except KeyError:
            raise DomainError(f"Unknown SKU '{sku}'. Use search_products to find valid SKUs.") from None

    def _order(self, order_id: str) -> Order:
        try:
            return self._state.orders[order_id]
        except KeyError:
            raise DomainError(f"Unknown order '{order_id}'. Use list_orders to find valid order IDs.") from None

    def search_products(self, query: str = "", category: str | None = None) -> dict[str, Any]:
        """Keyword search. Products matching every term come first; if none do, products matching
        some terms are returned as partial matches. Never guesses beyond the catalog text."""
        terms = _terms(query)
        pool = [
            p
            for p in self._state.products.values()
            if category is None or p.category.lower() == category.strip().lower()
        ]
        scored = [(len(terms & _terms(f"{p.name} {p.sku} {p.category}")), p) for p in pool]
        full = [p for n, p in scored if n == len(terms)]
        if full or not terms:
            hits, match = full, "all_terms"
        else:
            best = max((n for n, _ in scored), default=0)
            hits, match = ([p for n, p in scored if n == best] if best else []), ("partial" if best else "none")
        result: dict[str, Any] = {
            "match": match,
            "count": len(hits),
            "products": [
                {"sku": p.sku, "name": p.name, "category": p.category, "unit_price": p.unit_price, "stock": p.stock}
                for p in sorted(hits, key=lambda p: p.sku)
            ],
        }
        if match != "all_terms":
            categories = sorted({p.category for p in self._state.products.values()})
            result["hint"] = (
                "No product matches every term. Try fewer or different keywords, or browse a category: "
                + ", ".join(categories)
                + "."
            )
        return result

    def get_product(self, sku: str) -> dict[str, Any]:
        return self._product(sku).model_dump()

    def list_low_stock(self) -> list[dict[str, Any]]:
        low = [p for p in self._state.products.values() if p.stock < p.reorder_point]
        return [
            {
                "sku": p.sku,
                "name": p.name,
                "stock": p.stock,
                "reorder_point": p.reorder_point,
                "unit_cost": p.unit_cost,
                "supplier": p.supplier,
            }
            for p in sorted(low, key=lambda p: p.sku)
        ]

    def list_orders(self, status: OrderStatus | None = None, customer: str | None = None) -> list[dict[str, Any]]:
        out = [
            o
            for o in self._state.orders.values()
            if (status is None or o.status == status)
            and (customer is None or o.customer.lower() == customer.strip().lower())
        ]
        return [o.model_dump() for o in sorted(out, key=lambda o: o.id)]

    def get_budget(self) -> dict[str, float]:
        return {"purchase_budget": round(self._state.purchase_budget, 2)}

    # -------------------------------------------------------------- mutations
    def create_order(self, customer: str, lines: list[OrderLine]) -> dict[str, Any]:
        """Reserve stock for every line, or for none of them (atomic)."""
        customer = customer.strip()
        if not customer:
            raise DomainError("customer must not be empty.")
        if not lines:
            raise DomainError("An order needs at least one line.")
        merged: dict[str, int] = {}
        for line in lines:
            merged[line.sku] = merged.get(line.sku, 0) + line.qty
        for sku, qty in merged.items():
            product = self._product(sku)
            if product.stock < qty:
                raise DomainError(
                    f"Insufficient stock for {sku}: requested {qty}, available {product.stock}. No stock was reserved."
                )
        for sku, qty in merged.items():
            self._state.products[sku].stock -= qty
        order_id = f"ORD-{self._state.next_order:04d}"
        self._state.next_order += 1
        order = Order(id=order_id, customer=customer, lines=[OrderLine(sku=s, qty=q) for s, q in merged.items()])
        self._state.orders[order_id] = order
        return order.model_dump()

    def cancel_order(self, order_id: str) -> dict[str, Any]:
        order = self._order(order_id)
        if order.status != "reserved":
            raise DomainError(f"Order {order_id} is {order.status} and cannot be cancelled.")
        for line in order.lines:
            self._state.products[line.sku].stock += line.qty
        order.status = "cancelled"
        return order.model_dump()

    def ship_order(self, order_id: str) -> dict[str, Any]:
        order = self._order(order_id)
        if order.status != "reserved":
            raise DomainError(f"Order {order_id} is {order.status} and cannot be shipped.")
        order.status = "shipped"
        return order.model_dump()

    def create_purchase_order(self, sku: str, qty: int) -> dict[str, Any]:
        if qty <= 0:
            raise DomainError("qty must be a positive integer.")
        product = self._product(sku)
        cost = round(product.unit_cost * qty, 2)
        if cost > self._state.purchase_budget + 1e-9:
            raise DomainError(
                f"Purchase order for {qty} x {sku} costs {cost:.2f} EUR, above the remaining budget "
                f"of {self._state.purchase_budget:.2f} EUR. Nothing was ordered."
            )
        self._state.purchase_budget = round(self._state.purchase_budget - cost, 2)
        po_id = f"PO-{self._state.next_po:04d}"
        self._state.next_po += 1
        po = PurchaseOrder(id=po_id, sku=sku, qty=qty, supplier=product.supplier, cost=cost)
        self._state.purchase_orders[po_id] = po
        return po.model_dump()
