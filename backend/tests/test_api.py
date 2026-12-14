import os
import asyncio
from importlib import reload

from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./data/test-damaruk.db"
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_MODEL"] = ""

from backend.app import config  # noqa: E402
from backend.app.agent import AgentOrchestrator, AgentPlan, ToolCall  # noqa: E402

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


def test_planner_routes_supported_intents():
    planner = AgentOrchestrator(config.get_settings())

    stock_plan = planner.plan("What is Google stock price?")
    assert stock_plan.intent == "stock_quote"
    assert stock_plan.tool_calls[0] == ToolCall(
        "mcp:local:market_quote", {"symbol": "GOOG"}
    )

    news_plan = planner.plan("Analyze sentiment on Tesla news")
    assert news_plan.intent == "news_sentiment"
    assert news_plan.tool_calls[0].name == "mcp:local:market_news_sentiment"
    assert news_plan.tool_calls[0].arguments == {"query": "tesla", "limit": 5}

    web_plan = planner.plan("/fetch https://example.com")
    assert web_plan.intent == "fetch_url"
    assert web_plan.tool_calls[0].name == "web.fetch"

    chat_plan = planner.plan("Hello Damaruk")
    assert chat_plan.route == "llm"
    assert chat_plan.tool_calls == ()


def test_vague_news_prompt_uses_generic_chat():
    planner = AgentOrchestrator(config.get_settings())
    plan = planner.plan("Do sentimental analysis on the data or news received")
    assert plan.intent == "general_chat"
    assert plan.route == "llm"


def test_unknown_tool_is_rejected():
    response = client.post(
        "/api/v1/tools/not-a-tool",
        json={"arguments": {}, "approval": True},
    )
    assert response.status_code == 400
    assert "Unknown tool" in response.json()["detail"]


def test_tool_arguments_are_validated_against_schema():
    response = client.post(
        "/api/v1/tools/web.fetch",
        json={"arguments": {}, "approval": True},
    )
    assert response.status_code == 400
    assert "Invalid arguments for tool 'web.fetch'" in response.json()["detail"]
    assert "url" in response.json()["detail"]


def test_discovered_mcp_schema_rejects_invalid_arguments(monkeypatch):
    async def fake_list_tools():
        return [
            {
                "name": "mcp:local:market_quote",
                "description": "Quote",
                "permission": "read-only",
                "input_schema": {
                    "type": "object",
                    "properties": {"symbol": {"type": "string", "minLength": 1}},
                    "required": ["symbol"],
                    "additionalProperties": False,
                },
            }
        ]

    monkeypatch.setattr(main.mcp_gateway, "list_tools", fake_list_tools)
    response = client.post(
        "/api/v1/tools/mcp:local:market_quote",
        json={"arguments": {}, "approval": True},
    )
    assert response.status_code == 400
    assert "Invalid arguments for tool 'mcp:local:market_quote'" in response.json()[
        "detail"
    ]


def test_tool_loop_limit_is_enforced():
    calls = tuple(ToolCall("web.fetch", {"url": "https://example.com"}) for _ in range(4))
    plan = AgentPlan(
        intent="test",
        route="web_tool",
        tool_calls=calls,
    )
    try:
        asyncio.run(main.execute_plan(plan))
    except RuntimeError as exc:
        assert "maximum" in str(exc)
    else:
        raise AssertionError("tool loop limit was not enforced")
