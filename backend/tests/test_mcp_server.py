from fastapi.testclient import TestClient

from mcp_server.main import app

client = TestClient(app)


def test_tools_list():
    response = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": "1", "method": "tools/list", "params": {}},
    )
    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert {"ping", "utc_time", "market_quote", "market_news_sentiment"} <= names


def test_ping_tool():
    response = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": "2",
            "method": "tools/call",
            "params": {"name": "ping", "arguments": {}},
        },
    )
    assert response.status_code == 200
    assert response.json()["result"]["text"] == "pong"


def test_news_sentiment_invalid_limit():
    response = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": "3",
            "method": "tools/call",
            "params": {
                "name": "market_news_sentiment",
                "arguments": {"query": "google", "limit": 20},
            },
        },
    )
    assert response.status_code == 200
    assert response.json()["error"]["code"] == -32602
