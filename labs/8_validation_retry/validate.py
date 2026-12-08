import json

from anthropic import Anthropic
from anthropic.types import MessageParam, UserMessageParam
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

MODEL = "claude-sonnet-5-5"

SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "order_id": {"type": ["string", "null"]},
        "item": {"type": "string"},
        "reason": {"type": "string", "enum": ["damaged", "wrong item", "other"]},
    },
    "required": ["order_id", "item", "reason"],
    "additionalProperties": False,
}


def ask_claude(messages: list[MessageParam]):
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        messages=messages,
    )

    for block in response.content:
        if block.type == "text":
            return block.text


def is_valid_oder_id(order_id: str) -> bool:
    return (
        order_id.startswith("ORD-") and len(order_id) == 12 and order_id[4:].isdigit()
    )


def extract(email):
    prompt = f"Extract the return request from this customer email.\n\n{email}"
    messages: list[MessageParam] = [
        {
            "role": "user",
            "content": prompt,
        }
    ]

    for attemp in [1, 2, 3]:
        text = ask_claude(messages)
        data = json.loads(text)
        order_id = data.get("order_id")
        if order_id is None or is_valid_oder_id(order_id):
            return data

        error = order_id + " is invalid"
        print(f"Attempt {attemp}: {error}")
        messages.append({"role": "assistant", "content": text})
        feedback = error + ". Please fix it or use null"
        messages.append(
            {
                "role": "user",
                "content": feedback,
            }
        )
    return None


EMAIL = [
    "Hi, I recently received my order ORD-12345678, but the item I got was not what I ordered. I ordered a blue sweater, but I received a red one instead. I'd like to return it and get the correct item. Please let me know how to proceed. Thank you.",
    "Hello, I received my order yesterday, but the item was damaged when it arrived. The packaging was torn, and the product itself has a scratch on it. I would like to return it and get a replacement. Please advise on the return process. Thanks.",
    "Dear customer service, I received my order ORD-8721, but the item I got was not what I ordered. I ordered a pair of shoes, but I received a hat instead. I'd like to return it and get the correct item. Please let me know how to proceed. Thank you.",
]

for email in EMAIL:
    print(extract(email))
