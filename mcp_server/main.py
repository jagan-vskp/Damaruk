from datetime import UTC, datetime
import re
from typing import Any
from urllib.parse import quote_plus
import xml.etree.ElementTree as ET

import httpx
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Damaruk Local MCP Server", version="0.1.0")
POSITIVE_WORDS = {
    "gain",
    "gains",
    "growth",
    "beat",
    "beats",
    "surge",
    "surges",
    "bullish",
    "up",
    "record",
    "strong",
}
NEGATIVE_WORDS = {
    "loss",
    "losses",
    "drop",
    "drops",
    "fall",
    "falls",
    "bearish",
    "down",
    "weak",
    "lawsuit",
    "probe",
}
STOP_WORDS = {
    "the",
    "a",
    "an",
    "data",
    "news",
    "received",
    "analysis",
    "analyze",
    "sentiment",
    "market",
    "or",
}


class RPCRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: str | int | None = None
    method: str
    params: dict = Field(default_factory=dict)


def _rpc_result(request_id: str | int | None, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(
    request_id: str | int | None, code: int, message: str
) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _tools() -> list[dict[str, Any]]:
    return [
        {
            "name": "ping",
            "description": "Health check tool that returns pong.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "utc_time",
            "description": "Returns the current UTC time.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "market_quote",
            "description": "Fetch delayed market quote from Yahoo Finance for a stock symbol.",
            "inputSchema": {
                "type": "object",
                "properties": {"symbol": {"type": "string", "minLength": 1}},
                "required": ["symbol"],
                "additionalProperties": False,
            },
        },
        {
            "name": "market_news_sentiment",
            "description": "Fetch recent market/news headlines and return a simple sentiment score.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "minLength": 1},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    ]


async def _market_quote(symbol: str) -> dict[str, Any]:
    cleaned = symbol.strip().upper()
    if not cleaned:
        raise ValueError("symbol is required")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{cleaned}?interval=1d&range=5d"
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
        response = await client.get(url, headers={"User-Agent": "Damaruk-MCP/0.1"})
        response.raise_for_status()
        payload = response.json()
    try:
        result = payload["chart"]["result"][0]
        meta = result["meta"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Quote response format was invalid") from exc
    return {
        "symbol": cleaned,
        "currency": meta.get("currency"),
        "exchange": meta.get("exchangeName"),
        "price": meta.get("regularMarketPrice"),
        "previous_close": meta.get("previousClose"),
        "market_state": meta.get("marketState"),
    }


def _sentiment_score(text: str) -> int:
    words = re.findall(r"[a-zA-Z]+", text.lower())
    positive = sum(1 for word in words if word in POSITIVE_WORDS)
    negative = sum(1 for word in words if word in NEGATIVE_WORDS)
    return positive - negative


def _extract_headlines_from_rss(xml_payload: str, limit: int) -> list[str]:
    try:
        root = ET.fromstring(xml_payload)
    except ET.ParseError as exc:
        raise ValueError("News feed response was invalid XML") from exc
    headlines: list[str] = []
    for item in root.findall(".//item"):
        title = item.findtext("title", default="").strip()
        if title:
            headlines.append(title)
        if len(headlines) >= limit:
            break
    return headlines


def _normalize_news_query(query: str) -> str:
    words = [word for word in re.findall(r"[a-zA-Z0-9]+", query.lower()) if word]
    filtered = [word for word in words if word not in STOP_WORDS]
    filtered = [word for word in filtered if len(word) >= 3]
    normalized = " ".join(filtered).strip()
    return normalized or query.strip()


async def _market_news_sentiment(query: str, limit: int = 5) -> dict[str, Any]:
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("query is required")
    if limit < 1 or limit > 10:
        raise ValueError("limit must be between 1 and 10")
    normalized_query = _normalize_news_query(cleaned)
    url = (
        "https://news.google.com/rss/search?"
        f"q={quote_plus(normalized_query)}&hl=en-US&gl=US&ceid=US:en"
    )
    fallback_url = "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en"
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        response = await client.get(url, headers={"User-Agent": "Damaruk-MCP/0.1"})
        response.raise_for_status()
        headlines = _extract_headlines_from_rss(response.text, limit)
        if not headlines:
            fallback_response = await client.get(
                fallback_url, headers={"User-Agent": "Damaruk-MCP/0.1"}
            )
            fallback_response.raise_for_status()
            fallback_titles = _extract_headlines_from_rss(
                fallback_response.text, max(limit * 3, 10)
            )
            query_terms = {
                term for term in re.findall(r"[a-zA-Z0-9]+", normalized_query.lower()) if term
            }
            filtered = [
                title
                for title in fallback_titles
                if any(term in title.lower() for term in query_terms)
            ]
            headlines = (filtered or fallback_titles)[:limit]
    if not headlines:
        return {
            "query": cleaned,
            "normalized_query": normalized_query,
            "headline_count": 0,
            "sentiment_score": 0.0,
            "sentiment_label": "insufficient_data",
            "headlines": [],
            "warning": "No headlines found from available sources for the query.",
        }
    scored = [{"headline": item, "score": _sentiment_score(item)} for item in headlines]
    total = sum(item["score"] for item in scored)
    average = total / len(scored)
    if average > 0.3:
        label = "positive"
    elif average < -0.3:
        label = "negative"
    else:
        label = "neutral"
    return {
        "query": cleaned,
        "normalized_query": normalized_query,
        "headline_count": len(scored),
        "sentiment_score": round(average, 3),
        "sentiment_label": label,
        "headlines": scored,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/mcp")
async def mcp(request: RPCRequest) -> dict[str, Any]:
    if request.jsonrpc != "2.0":
        return _rpc_error(request.id, -32600, "Only JSON-RPC 2.0 is supported")
    if request.method == "tools/list":
        return _rpc_result(request.id, {"tools": _tools()})
    if request.method != "tools/call":
        return _rpc_error(request.id, -32601, f"Method not found: {request.method}")
    tool_name = request.params.get("name")
    arguments = request.params.get("arguments", {})
    if not isinstance(tool_name, str):
        return _rpc_error(request.id, -32602, "tools/call requires a tool name")
    if not isinstance(arguments, dict):
        return _rpc_error(request.id, -32602, "arguments must be an object")

    try:
        if tool_name == "ping":
            result = {"text": "pong"}
        elif tool_name == "utc_time":
            result = {"utc": datetime.now(UTC).isoformat()}
        elif tool_name == "market_quote":
            quote = await _market_quote(str(arguments.get("symbol", "")))
            result = quote
        elif tool_name == "market_news_sentiment":
            query = str(arguments.get("query", ""))
            limit_value = arguments.get("limit", 5)
            if not isinstance(limit_value, int):
                raise ValueError("limit must be an integer")
            result = await _market_news_sentiment(query, limit_value)
        else:
            return _rpc_error(request.id, -32601, f"Unknown tool: {tool_name}")
    except ValueError as exc:
        return _rpc_error(request.id, -32602, str(exc))
    except httpx.HTTPError as exc:
        return _rpc_error(request.id, -32001, f"Remote market API failed: {exc}")
    return _rpc_result(request.id, result)
