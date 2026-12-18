import json
from typing import cast

from anthropic import Anthropic
from anthropic.types import (
    MessageParam,
    ToolResultBlockParam,
    ToolUnionParam,
)

# Everything below this line is ordinary Claude API code.
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

# The model name lives in one constant, so a later update changes one line.
MODEL = "claude-sonnet-5-5"
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Return are accepted within 30 days of delivery. "
    "Use tools to look up orders and to start returns. "
    "The start_return tool checks the return policy, do not judge it yourself."
    "Answer in one or two sentences."
)


class Order(dict):
    item: str
    status: str
    delivered_days_ago: int


ORDERS: dict[str, Order] = {
    "ORD-12345678": Order(item="jacket", status="delivered", delivered_days_ago=20),
    "ORD-87654321": Order(item="shoes", status="delivered", delivered_days_ago=40),
}

TOOLS: list[ToolUnionParam] = [
    {
        "name": "lookup_order",
        "description": "Looks up an order by its order number. Returns the item, status, and how many days ago it was delivered.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_number": {
                    "type": "string",
                },
            },
            "required": ["order_number"],
        },
    },
    {
        "name": "start_return",
        "description": "Starts a return for a delivered order that is inside the 30-day window. Returns the return label number.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_number": {
                    "type": "string",
                },
            },
            "required": ["order_number"],
        },
    },
]


def lookup_order(order_number: str) -> dict[str, str | Order]:
    order = ORDERS.get(order_number)
    if order is None:
        return {"found": "false", "message": f"Order {order_number} not found."}
    return {"found": "true", "order": order}


def start_return(order_number: str) -> dict[str, str | bool]:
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
            "message": f"Order {order_number} is outside the 30-day return window.",
        }
    return {"isError": False, "return_label_number": f"RET-{order_number}"}


TOOL_DISPATCH = {
    "lookup_order": lookup_order,
    "start_return": start_return,
}


def handle(message: str):
    turn = 0
    message: list[MessageParam] = [
        {
            "role": "user",
            "content": message,
        },
    ]
    while True:
        turn += 1

        response = client.messages.create(
            model=MODEL,
            system=SYSTEM,
            messages=message,
            max_tokens=500,
            tools=TOOLS,
            output_config={"effort": "low"},
        )

        print(f"\nTurn {turn}: stop_reason={response.stop_reason}")
        if response.stop_reason != "tool_use":
            break

        message.append({"role": "assistant", "content": response.content})

        tool_result: list[ToolResultBlockParam] = []
        for block in response.content:
            if block.type == "tool_use":
                tool_input = cast(dict[str, str], block.input)
                output = TOOL_DISPATCH[block.name](**tool_input)
                print(f"Tool use: {block.name}({block.input}) -> {output}")
                tool_result.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(output),
                        "is_error": bool(output.get("isError", False)),
                    }
                )
        message.append({"role": "user", "content": tool_result})

    for block in response.content:
        if block.type == "text":
            print(f"Assistant: {block.text}")


handle("I want to return my jacket from order ORD-234.")
handle("I want to return order ORD-87654321.")
