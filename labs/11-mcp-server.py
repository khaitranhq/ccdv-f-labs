from mcp.server import MCPServer

server = MCPServer("shopassist")


class Order(dict):
    item: str
    status: str
    delivered_days_ago: int


ORDERS: dict[str, Order] = {
    "ORD-12345678": Order(item="jacket", status="delivered", delivered_days_ago=20),
    "ORD-87654321": Order(item="shoes", status="delivered", delivered_days_ago=40),
}


def log(message: str):
    with open("/tmp/ccdv-lab/11-mcp-server.log", "a") as f:
        f.write(message + "\n")


@server.tool()
def lookup_order(order_number: str) -> dict[str, str | Order]:
    """Looks up an order by its order number. Returns the item, status, and how many days ago it was delivered."""
    log(f"lookup_order called with order_number={order_number}")
    order = ORDERS.get(order_number)
    if order is None:
        return {"found": "false", "message": f"Order {order_number} not found."}
    return {"found": "true", "order": order}


@server.tool()
def start_return(order_number: str) -> dict[str, str | bool]:
    """Starts a return for a delivered order that is inside the 30-day window. Returns the return label number."""
    log(f"start_return called with order_number={order_number}")
    order = ORDERS.get(order_number)
    if order is None:
        return {
            "isError": False,
            "errorCategory": "data",
            "isRetryable": False,
            "message": f"Order {order_number} not found.",
        }
    if order["delivered_days_ago"] > 30:
        return {
            "isError": True,
            "errorCategory": "business",
            "isRetryable": False,
            "message": f"Order {order_number} was delivered more than 30 days ago.",
        }
    return {"return_label_number": f"RET-{order_number[-8:]}"}


if __name__ == "__main__":
    server.run(transport="stdio")
