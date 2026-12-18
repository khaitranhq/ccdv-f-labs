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
    "Returns are accepted within 30 days of delivery. "
    "Answer in one or two sentences."
    "Use tools to look up orders and to start returns."
)


class Order(dict):
    item: str
    status: str
    delivered_days_ago: int


ORDERS: dict[str, Order] = {
    "ORD-12345678": Order(item="jacket", status="delivered", delivered_days_ago=20),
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
    }
]


def lookup_order(order_number: str) -> Order | None:
    """Looks up an order by its order number."""
    return ORDERS.get(order_number)


TOOL_DISPATCH = {
    "lookup_order": lookup_order,
}

turn = 0
message: list[MessageParam] = [
    {"role": "user", "content": "I want to return my jacket from order ORD-12345678."},
]
while True:
    turn += 1

    response = client.messages.create(
        model=MODEL, system=SYSTEM, messages=message, max_tokens=500, tools=TOOLS
    )

    print(f"\nTurn {turn}: stop_reason={response.stop_reason}")
    if response.stop_reason != "tool_use":
        break

    message.append({"role": "assistant", "content": response.content})

    tool_result: list[ToolResultBlockParam] = []
    for block in response.content:
        if block.type == "tool_use":
            print(f"Tool use: {block.name}({block.input})")
            tool_input = cast(dict[str, str], block.input)
            output = TOOL_DISPATCH[block.name](**tool_input)
            tool_result.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(output),
                }
            )
    message.append({"role": "user", "content": tool_result})

for block in response.content:
    if block.type == "text":
        print(f"Assistant: {block.text}")
