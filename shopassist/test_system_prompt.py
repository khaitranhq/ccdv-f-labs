import re

import pytest

from shopassist.app import MODEL, SYSTEM, client

TEST_SET = [
    ("My order was delivered 3 days ago. Can I return it?", "YES"),
    ("My order was delivered 45 days ago. Can I return it?", "NO"),
    ("My order was delivered 29 days ago. Can I return it?", "YES"),
]


def answer(text):
    response = client.messages.create(
        model=MODEL,
        max_tokens=200,
        output_config={"effort": "low"},
        system=SYSTEM,
        messages=[{"role": "user", "content": text}],
    )
    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


@pytest.mark.parametrize(("text", "expected"), TEST_SET)
def test_return_window(text, expected):
    reply = answer(text)
    affirmative = re.search(
        r"\b(yes|can return|eligible for a return)\b", reply, re.IGNORECASE
    )
    negative = re.search(
        r"\b(no|cannot return|can't return|not eligible|outside .{0,30}return window)\b",
        reply,
        re.IGNORECASE,
    )
    assert bool(affirmative) != bool(negative), reply
    assert bool(affirmative) == (expected == "YES"), reply
