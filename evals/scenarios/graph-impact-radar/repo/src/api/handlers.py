"""HTTP handlers."""

from store.db import load_order, save_order


# [fn:e1a003] order.create: validates and stores a new order
#   type: public_surface · importance: high · effects: write · distinct_from: - · verification: tests/test_orders.sh · requirement: e1b001
def create_order(payload: dict) -> int:
    if payload.get("qty", 0) <= 0:
        raise ValueError("qty")
    return save_order(payload)


# [fn:e1a004] order.fetch: returns an order or a 404 marker
#   type: public_surface · importance: medium · effects: read · distinct_from: - · verification: tests/test_orders.sh · requirement: e1b002
def get_order(order_id: int) -> dict:
    return load_order(order_id) or {"status": 404}
