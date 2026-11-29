import base64
import binascii
import json
from datetime import date
from typing import Literal, Required, TypedDict
from uuid import uuid4

from anthropic import Anthropic, APIError
from anthropic.types import (
    AssistantMessageParam,
    ImageBlockParam,
    TextBlockParam,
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


class ImageIn(BaseModel):
    media_type: Literal["image/jpeg", "image/png", "image/gif", "image/webp"]
    data: str


class ChatIn(BaseModel):
    session_id: str
    text: str
    images: list[ImageIn] = Field(default_factory=list)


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
        reply = ""
        try:
            with client.messages.stream(
                model=MODEL,
                max_tokens=200,
                output_config={"effort": "low"},
                system=SYSTEM,
                messages=history,
            ) as stream:
                for text in stream.text_stream:
                    reply += text
                    yield json.dumps({"type": "text", "text": text}) + "\n"
                message = stream.get_final_message()
            history.append({"role": "assistant", "content": reply})
            yield (
                json.dumps({"type": "done", "input_tokens": message.usage.input_tokens})
                + "\n"
            )
        except APIError:
            history.pop()  # Do not leave a user turn without its assistant response.
            yield (
                json.dumps({"type": "error", "message": "Failed to generate reply"})
                + "\n"
            )

    return StreamingResponse(generate(), media_type="application/x-ndjson")


app.mount("/", StaticFiles(directory="shopassist/static", html=True))
