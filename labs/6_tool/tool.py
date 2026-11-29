import json
from datetime import date
from typing import Literal, Required, TypedDict

from anthropic import Anthropic
from anthropic.types import (
    MessageParam,
    ToolParam,
)
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()


class Order(TypedDict):
    order_id: Required[str]
    item: Required[str]
    status: Required[Literal["delivered", "shipped", "processing", "cancelled"]]
    delivery_date: date | None


class ToolError(dict):
    error: str


MODEL = "claude-sonnet-5-5"
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Returns are accepted within 30 days of delivery. "
    "Answer in one or two sentences."
)
ORDERS: list[Order] = [
    Order(
        order_id="ORD-12345678",
        item="jacket",
        status="delivered",
        delivery_date=date(2026, 11, 23),
    ),
]
TOOLS: list[ToolParam] = [
    {
        "name": "lookup_order",
        "description": "Lookup an order by its ID and return the order details.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The order ID, like ORD-12345678, to look up.",
                }
            },
            "required": ["order_id"],
        },
    }
]


def lookup_order(order_id: str) -> Order | ToolError:
    for order in ORDERS:
        if order["order_id"] == order_id:
            return order
    return ToolError(error=f"Order {order_id} not found.")


def lookup_order_content(order_id: object) -> str:
    if not isinstance(order_id, str):
        return json.dumps(ToolError(error="order_id must be a string."))

    result = lookup_order(order_id)
    content = json.dumps(result, default=date.isoformat)
    if "status" not in result:
        return content
    if result["status"] != "delivered":
        return content + " This order has not been delivered."
    if result["delivery_date"] is None:
        return content + " Delivery date is unknown."

    days_ago = (date.today() - result["delivery_date"]).days
    return content + f" Delivered {days_ago} days ago."


messages: list[MessageParam] = [
    {
        "role": "user",
        "content": "Can I return the jacket of the order ORD-12345678?",
    }
]

response = client.messages.create(
    model=MODEL,
    max_tokens=300,
    output_config={"effort": "low"},
    system=SYSTEM,
    tools=TOOLS,
    messages=messages,
)

print("stop_reason", response.stop_reason)

for block in response.content:
    if block.type == "tool_use":
        tool_name = block.name
        tool_input = block.input
        print(f"Tool use: {tool_name} with input {tool_input}")
        if tool_name == "lookup_order":
            content = lookup_order_content(tool_input.get("order_id"))

            messages.append({"role": "assistant", "content": response.content})
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": content,
                        },
                    ],
                }
            )

final_response = client.messages.create(
    model=MODEL,
    max_tokens=300,
    output_config={"effort": "low"},
    system=SYSTEM,
    tools=TOOLS,
    messages=messages,
)
print("stop_reason", final_response.stop_reason)
for block in final_response.content:
    if block.type == "text":
        print("Assistant:", block.text)
