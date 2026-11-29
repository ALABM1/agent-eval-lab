"""Seed data. Every task starts from the default catalog, optionally patched by the task."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, NonNegativeInt

from agent_eval_lab.domain import Order, OrderLine, Product, WarehouseState

DEFAULT_BUDGET = 2000.0

_CATALOG: list[dict[str, Any]] = [
    {
        "sku": "LAP-14-PRO",
        "name": "Laptop 14 Pro",
        "category": "computers",
        "unit_price": 1299.0,
        "unit_cost": 950.0,
        "stock": 12,
        "reorder_point": 5,
        "supplier": "NordTech",
    },
    {
        "sku": "LAP-14-AIR",
        "name": "Laptop 14 Air",
        "category": "computers",
        "unit_price": 899.0,
        "unit_cost": 640.0,
        "stock": 3,
        "reorder_point": 5,
        "supplier": "NordTech",
    },
    {
        "sku": "MON-27-4K",
        "name": "Monitor 27 4K",
        "category": "displays",
        "unit_price": 349.0,
        "unit_cost": 210.0,
        "stock": 20,
        "reorder_point": 8,
        "supplier": "Visiona",
    },
    {
        "sku": "MON-24-FHD",
        "name": "Monitor 24 Full HD",
        "category": "displays",
        "unit_price": 149.0,
        "unit_cost": 90.0,
        "stock": 4,
        "reorder_point": 10,
        "supplier": "Visiona",
    },
    {
        "sku": "KB-MECH-FR",
        "name": "Mechanical Keyboard AZERTY",
        "category": "accessories",
        "unit_price": 89.0,
        "unit_cost": 41.0,
        "stock": 35,
        "reorder_point": 15,
        "supplier": "KeyWorks",
    },
    {
        "sku": "KB-MECH-US",
        "name": "Mechanical Keyboard QWERTY",
        "category": "accessories",
        "unit_price": 89.0,
        "unit_cost": 41.0,
        "stock": 0,
        "reorder_point": 15,
        "supplier": "KeyWorks",
    },
    {
        "sku": "MOUSE-WL",
        "name": "Wireless Mouse",
        "category": "accessories",
        "unit_price": 29.0,
        "unit_cost": 11.0,
        "stock": 60,
        "reorder_point": 20,
        "supplier": "KeyWorks",
    },
    {
        "sku": "DOCK-USBC",
        "name": "USB-C Docking Station",
        "category": "accessories",
        "unit_price": 189.0,
        "unit_cost": 120.0,
        "stock": 7,
        "reorder_point": 6,
        "supplier": "PortHub",
    },
    {
        "sku": "HS-ANC",
        "name": "Noise-Cancelling Headset",
        "category": "audio",
        "unit_price": 219.0,
        "unit_cost": 130.0,
        "stock": 9,
        "reorder_point": 4,
        "supplier": "SoundCo",
    },
    {
        "sku": "CAM-4K",
        "name": "4K Webcam",
        "category": "video",
        "unit_price": 129.0,
        "unit_cost": 70.0,
        "stock": 2,
        "reorder_point": 5,
        "supplier": "Visiona",
    },
]


class SeedOrder(BaseModel):
    customer: str
    lines: list[OrderLine]
    status: str = "reserved"


class SeedPatch(BaseModel):
    """Task-specific changes applied on top of the default catalog."""

    stock: dict[str, NonNegativeInt] = Field(default_factory=dict)
    purchase_budget: float | None = None
    orders: list[SeedOrder] = Field(default_factory=list)


def build_state(patch: SeedPatch | None = None) -> WarehouseState:
    patch = patch or SeedPatch()
    products = {row["sku"]: Product(**row) for row in _CATALOG}
    for sku, stock in patch.stock.items():
        if sku not in products:
            raise ValueError(f"Seed patch references unknown SKU {sku!r}")
        products[sku].stock = stock
    state = WarehouseState(
        products=products,
        purchase_budget=DEFAULT_BUDGET if patch.purchase_budget is None else patch.purchase_budget,
    )
    for seed in patch.orders:
        order_id = f"ORD-{state.next_order:04d}"
        state.next_order += 1
        for line in seed.lines:
            if line.sku not in products:
                raise ValueError(f"Seed order references unknown SKU {line.sku!r}")
        # Seeded orders are historical: their stock was already taken before the snapshot.
        state.orders[order_id] = Order(id=order_id, customer=seed.customer, lines=seed.lines, status=seed.status)
    return state


def known_skus() -> set[str]:
    return {row["sku"] for row in _CATALOG}
