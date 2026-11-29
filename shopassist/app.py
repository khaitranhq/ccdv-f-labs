import base64
import binascii
from datetime import date
from typing import Literal
from uuid import uuid4

from anthropic import Anthropic
from anthropic.types import (
    AssistantMessageParam,
    ImageBlockParam,
    TextBlockParam,
    UserMessageParam,
)
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()
client = Anthropic()
app = FastAPI()


class Order(dict):
    order_number: str
    status: Literal["delivered", "shipped", "processing", "cancelled"]
    delivery_date: date


MODEL = "claude-sonnet-5-5"
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Returns are accepted within 30 days of delivery. "
    "Answer in one or two sentences."
)
HISTORIES: dict[str, list[UserMessageParam | AssistantMessageParam]] = {}
ORDERS: list[Order] = [
    Order(
        order_number="ORD-12345678",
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

    response = client.messages.create(
        model=MODEL,
        max_tokens=200,
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=history,
    )

    for block in response.content:
        if block.type == "text":
            reply = block.text

    history.append({"role": "assistant", "content": reply})

    return {"reply": reply, "input_tokens": response.usage.input_tokens}


app.mount("/", StaticFiles(directory="shopassist/static", html=True))
