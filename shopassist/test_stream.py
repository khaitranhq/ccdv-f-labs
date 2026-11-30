import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from shopassist import app as shop_app


def test_chat_streams_text_and_usage(monkeypatch):
    class FakeStream:
        def __iter__(self):
            for text in ["Hello", " there"]:
                yield SimpleNamespace(
                    type="content_block_delta",
                    delta=SimpleNamespace(type="text_delta", text=text),
                )

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def get_final_message(self):
            return SimpleNamespace(
                usage=SimpleNamespace(input_tokens=12),
                content=[{"type": "text", "text": "Hello there"}],
            )

    monkeypatch.setattr(shop_app.client.messages, "stream", lambda **_kwargs: FakeStream())
    session_id = "test-stream"
    shop_app.HISTORIES.pop(session_id, None)
    response = TestClient(shop_app.app).post(
        "/chat", json={"session_id": session_id, "text": "Hi"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert [json.loads(line) for line in response.text.splitlines()] == [
        {"type": "text", "text": "Hello"},
        {"type": "text", "text": " there"},
        {"type": "done", "input_tokens": 12},
    ]
    assert shop_app.HISTORIES[session_id][-1] == {
        "role": "assistant", "content": [{"type": "text", "text": "Hello there"}]
    }
    shop_app.HISTORIES.pop(session_id)
