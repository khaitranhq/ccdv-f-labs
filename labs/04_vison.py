import base64
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()

MODEL = "claude-sonnet-5-5"

with open(Path(__file__).with_name("4_label.png"), "rb") as f:
    image_bytes = base64.standard_b64encode(f.read()).decode()

response = client.messages.create(
    model=MODEL,
    max_tokens=300,
    output_config={"effort": "low"},
    messages=[
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": image_bytes,
                    },
                },
                {
                    "type": "text",
                    "text": "This is  a photo of shipping label."
                    "What is the order number, and which city was it shipped to?",
                },
            ],
        }
    ],
)

for block in response.content:
    if block.type == "text":
        print(block.text)

print("Input tokens:", response.usage.input_tokens)
