import base64
import binascii
import json
import logging
from datetime import date
from typing import Literal, Required, TypedDict
from uuid import uuid4

from anthropic import Anthropic, APIError
from anthropic.types import (
    AssistantMessageParam,
    ImageBlockParam,
    TextBlockParam,
    ToolParam,
    ToolResultBlockParam,
    UserMessageParam,
)
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()
client = Anthropic()
app = FastAPI()
logger = logging.getLogger("uvicorn.error")


class Order(TypedDict):
    order_id: Required[str]
    item: Required[str]
    status: Required[Literal["delivered", "shipped", "processing", "cancelled"]]
    delivery_date: Required[date]


MODEL = "claude-sonnet-5-5"
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Returns are accepted within 30 days of delivery. "
    "Answer in one or two sentences."
)
HISTORIES: dict[str, list[UserMessageParam | AssistantMessageParam]] = {}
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


class ImageIn(BaseModel):
    media_type: Literal["image/jpeg", "image/png", "image/gif", "image/webp"]
    data: str


class ChatIn(BaseModel):
    session_id: str
    text: str
    images: list[ImageIn] = Field(default_factory=list)


class ToolError(dict):
    error: str


def lookup_order(order_id: str) -> Order | ToolError:
    logger.info("lookup_order called with order_id=%s", order_id)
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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat/initialize")
def initialize_chat():
    session_id = uuid4()
    return {"session_id": str(session_id)}


@app.post("/chat")
def chat(body: ChatIn):
    content_blocks: list[TextBlockParam | ImageBlockParam] = []
    for image in body.images:
        # Image validation
        try:
            decodedImageData = base64.b64decode(image.data, validate=True)
        except binascii.Error, ValueError:
            raise HTTPException(status_code=400, detail="Invalid image data") from None
        if not decodedImageData or len(decodedImageData) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Images must be at most 5 MB")

        content_blocks.append(
            {
                "type": "image",
                "source": {
                    "media_type": image.media_type,
                    "data": image.data,
                    "type": "base64",
                },
            }
        )

    content_blocks.append(
        {
            "type": "text",
            "text": body.text,
        }
    )

    history = HISTORIES.setdefault(body.session_id, [])
    history.append(
        {
            "role": "user",
            "content": content_blocks,
        }
    )

    def generate():
        history_start = len(history) - 1
        input_tokens = 0
        try:
            while True:
                tool_results: list[ToolResultBlockParam] = []
                with client.messages.stream(
                    model=MODEL,
                    max_tokens=200,
                    output_config={"effort": "low"},
                    system=SYSTEM,
                    tools=TOOLS,
                    messages=history,
                ) as stream:
                    for event in stream:
                        if event.type == "content_block_delta":
                            if event.delta.type == "text_delta":
                                yield (
                                    json.dumps(
                                        {"type": "text", "text": event.delta.text}
                                    )
                                    + "\n"
                                )
                        elif event.type == "content_block_stop":
                            block = event.content_block
                            if block.type == "tool_use":
                                if block.name == "lookup_order":
                                    tool_input = block.input
                                    order_id = tool_input.get("order_id")
                                    result = lookup_order_content(order_id)
                                else:
                                    result = json.dumps(
                                        {"error": f"Unknown tool: {block.name}"}
                                    )
                                tool_results.append(
                                    {
                                        "type": "tool_result",
                                        "tool_use_id": block.id,
                                        "content": result,
                                        "is_error": block.name != "lookup_order",
                                    }
                                )
                    message = stream.get_final_message()
                input_tokens += message.usage.input_tokens
                history.append({"role": "assistant", "content": message.content})
                if not tool_results:
                    break
                history.append({"role": "user", "content": tool_results})
            yield (json.dumps({"type": "done", "input_tokens": input_tokens}) + "\n")
        except APIError:
            del history[history_start:]  # Roll back the entire failed turn.
            yield (
                json.dumps({"type": "error", "message": "Failed to generate reply"})
                + "\n"
            )

    return StreamingResponse(generate(), media_type="application/x-ndjson")


app.mount("/", StaticFiles(directory="shopassist/static", html=True))
