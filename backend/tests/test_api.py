import os
from importlib import reload

from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./data/test-damaruk.db"
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_MODEL"] = ""

from backend.app import config  # noqa: E402

config.get_settings.cache_clear()
from backend.app import database  # noqa: E402

reload(database)
from backend.app import main  # noqa: E402

reload(main)
main.init_database()
client = TestClient(main.app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_local_chat_persists_conversation():
    response = client.post("/api/v1/chat", json={"message": "Hello Damaruk"})
    assert response.status_code == 200
    result = response.json()
    assert result["conversation_id"]
    assert result["tool"] is None
    assert result["message"]["role"] == "assistant"

    conversation = client.get(
        f"/api/v1/conversations/{result['conversation_id']}"
    )
    assert conversation.status_code == 200
    assert [item["role"] for item in conversation.json()["messages"]] == [
        "user",
        "assistant",
    ]


def test_private_web_fetch_is_rejected():
    response = client.post(
        "/api/v1/chat", json={"message": "/fetch http://127.0.0.1:8000/health"}
    )
    assert response.status_code == 400
    assert "private or reserved" in response.json()["detail"]


def test_mcp_tool_requires_approval():
    response = client.post(
        "/api/v1/tools/mcp:example:tool",
        json={"arguments": {}, "approval": False},
    )
    assert response.status_code == 403
