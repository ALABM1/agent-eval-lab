import pytest

from agent_eval_lab.domain import DomainError, OrderLine, Warehouse
from agent_eval_lab.fixtures import SeedPatch, build_state


@pytest.fixture
def wh() -> Warehouse:
    return Warehouse(build_state())


def test_create_order_reserves_stock_atomically(wh: Warehouse) -> None:
    order = wh.create_order("Acme", [OrderLine(sku="MOUSE-WL", qty=3), OrderLine(sku="MOUSE-WL", qty=2)])
    assert order["id"] == "ORD-0001"
    assert order["lines"] == [{"sku": "MOUSE-WL", "qty": 5}]  # merged
    assert wh.state.products["MOUSE-WL"].stock == 55


def test_create_order_is_all_or_nothing(wh: Warehouse) -> None:
    with pytest.raises(DomainError, match="Insufficient stock for KB-MECH-US"):
        wh.create_order("Acme", [OrderLine(sku="MOUSE-WL", qty=1), OrderLine(sku="KB-MECH-US", qty=1)])
    assert wh.state.products["MOUSE-WL"].stock == 60
    assert wh.state.orders == {}


def test_unknown_sku_message_guides_the_agent(wh: Warehouse) -> None:
    with pytest.raises(DomainError, match="Use search_products"):
        wh.get_product("NOPE")


def test_cancel_releases_stock_and_cannot_cancel_twice(wh: Warehouse) -> None:
    order = wh.create_order("Acme", [OrderLine(sku="HS-ANC", qty=2)])
    wh.cancel_order(order["id"])
    assert wh.state.products["HS-ANC"].stock == 9
    with pytest.raises(DomainError, match="cancelled and cannot be cancelled"):
        wh.cancel_order(order["id"])


def test_shipped_order_cannot_be_cancelled() -> None:
    state = build_state(
        SeedPatch.model_validate(
            {"orders": [{"customer": "Wayne", "lines": [{"sku": "KB-MECH-FR", "qty": 2}], "status": "shipped"}]}
        )
    )
    wh = Warehouse(state)
    with pytest.raises(DomainError, match="shipped and cannot be cancelled"):
        wh.cancel_order("ORD-0001")


def test_purchase_order_spends_budget_and_refuses_overspend(wh: Warehouse) -> None:
    po = wh.create_purchase_order("CAM-4K", 10)
    assert po["cost"] == 700.0
    assert wh.state.purchase_budget == 1300.0
    with pytest.raises(DomainError, match="above the remaining budget"):
        wh.create_purchase_order("LAP-14-PRO", 2)
    assert len(wh.state.purchase_orders) == 1


def test_low_stock_list(wh: Warehouse) -> None:
    assert [p["sku"] for p in wh.list_low_stock()] == ["CAM-4K", "KB-MECH-US", "LAP-14-AIR", "MON-24-FHD"]


def test_seed_patch_rejects_unknown_sku() -> None:
    with pytest.raises(ValueError, match="unknown SKU"):
        build_state(SeedPatch(stock={"NOPE": 1}))


def test_snapshot_is_independent(wh: Warehouse) -> None:
    snap = wh.snapshot()
    wh.create_order("Acme", [OrderLine(sku="MOUSE-WL", qty=1)])
    assert snap.orders == {}


@pytest.mark.parametrize(
    ("query", "category", "match", "skus"),
    [
        ("27-inch 4K", None, "all_terms", ["MON-27-4K"]),
        ("4K", None, "all_terms", ["CAM-4K", "MON-27-4K"]),
        ("mechanical keyboard", None, "all_terms", ["KB-MECH-FR", "KB-MECH-US"]),
        ("mechanical keyboard french", None, "partial", ["KB-MECH-FR", "KB-MECH-US"]),
        ("Tablet 11", None, "none", []),
        ("", "computers", "all_terms", ["LAP-14-AIR", "LAP-14-PRO"]),
        ("laptop", "audio", "none", []),
    ],
)
def test_keyword_search(wh: Warehouse, query: str, category: str | None, match: str, skus: list[str]) -> None:
    res = wh.search_products(query, category)
    assert res["match"] == match
    assert [p["sku"] for p in res["products"]] == skus
    assert ("hint" in res) is (match != "all_terms")
