from uuid import uuid4

from anthropic import Anthropic
from anthropic.types import AssistantMessageParam, UserMessageParam
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()
client = Anthropic()
app = FastAPI()


MODEL = "claude-sonnet-5-5"
# TODO: test set for this system prompt
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Returns are accepted within 30 days of delivery. "
    "Answer in one or two sentences."
)
HISTORIES: dict[str, list[UserMessageParam | AssistantMessageParam]] = {}


class ChatIn(BaseModel):
    session_id: str
    text: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat/initialize")
def initialize_chat():
    session_id = uuid4()
    return {"session_id": str(session_id)}


@app.post("/chat")
def chat(body: ChatIn):
    history = HISTORIES.setdefault(body.session_id, [])
    history.append({"role": "user", "content": body.text})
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
