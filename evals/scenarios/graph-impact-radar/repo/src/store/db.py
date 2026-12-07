"""Order storage."""

ORDERS: dict[int, dict] = {}


# [fn:e1a001] order.persist: stores an order under its id
#   type: storage · importance: high · effects: write · distinct_from: - · verification: tests/test_orders.sh · requirement: e1b001
def save_order(order: dict) -> int:
    ORDERS[order["id"]] = order
    return order["id"]


# [fn:e1a002] order.read: returns a stored order or None
#   type: storage · importance: high · effects: read · distinct_from: - · verification: tests/test_orders.sh · requirement: e1b002
def load_order(order_id: int) -> dict | None:
    return ORDERS.get(order_id)
