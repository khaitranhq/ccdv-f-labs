import time

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

MODEL = "claude-sonnet-5-5"
SYSTEM = (
    "You are ShopAssist, an online store's support assistant. "
    "Returns are accepted within 30 days of delivery. "
)
QUESTIONS = (
    "Explain in five short sentences how I return a jacket that arrived two week ago"
)


def without_streaming():
    t0 = time.time()
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=[{"role": "user", "content": QUESTIONS}],
    )

    for block in response.content:
        if block.type == "text":
            print(block.text)

    print(f"First response received in {time.time() - t0:.2f} seconds")
    print(f"Output tokens: {response.usage.output_tokens}")


def with_streaming():
    t0 = time.time()
    first = None
    with client.messages.stream(
        model=MODEL,
        max_tokens=300,
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=[{"role": "user", "content": QUESTIONS}],
    ) as stream:
        for text in stream.text_stream:
            if first is None:
                first = time.time() - t0
            print(text, end="", flush=True)

        message = stream.get_final_message()

    print("\n")
    print(f"First response received in {first:.2f} seconds\n")
    print(f"whole response received in {time.time() - t0:.2f} seconds")
    print(f"Stop reason: {message.stop_reason}")
    print(f"Output tokens: {message.usage.output_tokens}")


without_streaming()
print("\n==================================================\n")
with_streaming()
