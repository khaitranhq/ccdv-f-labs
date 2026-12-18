import json

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

MODEL = "claude-sonnet-5-5"

SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "order_id": {"type": "string"},
        "item": {"type": "string"},
        "reason": {"type": "string", "enum": ["damaged", "wrong item", "other"]},
    },
    "required": ["order_id", "item", "reason"],
    "additionalProperties": False,
}


def extract(email):
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        messages=[
            {
                "role": "user",
                "content": f"Extract the return request from this customer email.\n\n{email}",
            }
        ],
    )

    for block in response.content:
        if block.type == "text":
            return json.loads(block.text)


EMAIL = [
    "Hi, I recently received my order #12345, but the item I got was not what I ordered. I ordered a blue sweater, but I received a red one instead. I'd like to return it and get the correct item. Please let me know how to proceed. Thank you.",
    "Hello, I received my order yesterday, but the item was damaged when it arrived. The packaging was torn, and the product itself has a scratch on it. I would like to return it and get a replacement. Please advise on the return process. Thanks.",
]

for email in EMAIL:
    print(extract(email))
