# Damaruk Beginner Guide (Start to End)

This guide explains the project as if you are building it for the first time.

---

## 1) What we are building

We are building **Damaruk**, a desktop AI assistant app:

- **Electron** gives us the desktop UI (chat window).
- **FastAPI** gives us backend APIs (chat, conversations, tools).
- **SQLite/PostgreSQL** store conversation history and audit logs.
- **Ollama** gives local free LLM responses.
- **MCP** adds external tool capabilities in a standard way.

---

## 2) Why the folders exist

At project root:

- `backend/` → Python backend APIs and business logic.
- `desktop/` → Electron desktop app.
- `mcp_server/` → local MCP server implementation (tools provider).
- `main.py` → starts backend API on port `8000`.
- `run_mcp_server.py` → starts local MCP server on port `9000`.
- `.env.example` → sample runtime config.
- `docker-compose.yml` → run database + api + mcp in containers.
- `SYSTEM_DESIGN.md` → architecture-level design.
- `README.md` → run/test instructions.

---

## 3) Backend build order (how this app is assembled)

### Step A: Configuration (`backend/app/config.py`)

We define a `Settings` class so all config comes from one place:

- database URL
- MCP servers JSON
- timeouts
- LLM base URL/model/API key

`get_settings()` uses cache so settings are loaded once and reused.

### Step B: Database setup (`backend/app/database.py`, `models.py`)

We configure SQLAlchemy engine + session and define tables:

- `conversations`
- `messages`
- `audit_events`

This lets us persist chat history and tool execution logs.

### Step C: API contracts (`backend/app/schemas.py`)

We define request/response shapes using Pydantic:

- `ChatRequest`, `ChatResponse`
- `ConversationRead`, `ConversationDetail`
- `ToolDefinition`, `ToolInvokeRequest`

This makes API validation strict and predictable.

### Step D: Tool implementations (`backend/app/tools.py`)

`web.fetch` tool is implemented with safety checks:

- public hosts only (blocks private/localhost)
- content-type restrictions
- response size limits
- redirect limits

### Step E: MCP client gateway (`backend/app/mcp.py`)

This reads `MCP_SERVERS_JSON` and speaks JSON-RPC:

- `tools/list` to discover tools
- `tools/call` to invoke tools

The backend exposes these MCP tools as:

`mcp:<server_name>:<tool_name>`

### Step F: Agent orchestrator (`backend/app/agent.py`)

It decides how to respond:

- If prompt matches `/fetch <url>`, run tool path.
- Else call LLM provider (Ollama endpoint by default).
- If LLM fails, return deterministic fallback.

### Step G: HTTP endpoints (`backend/app/main.py`)

Main endpoints:

- `GET /health`
- `GET/POST /api/v1/conversations`
- `GET /api/v1/conversations/{id}`
- `POST /api/v1/chat`
- `GET /api/v1/tools`
- `POST /api/v1/tools/{name}`

`POST /api/v1/tools/{name}` requires `approval: true` for MCP tools.

---

## 4) Desktop build order (`desktop/src`)

- `main.js` → creates Electron window with secure settings.
- `preload.js` → exposes only safe bridge (`apiBase`) to renderer.
- `index.html` + `styles.css` → UI layout/style.
- `renderer.js` → chat interactions:
  - call backend APIs
  - send message
  - render conversation
  - show health status

---

## 5) Local MCP server build order (`mcp_server/main.py`)

Why we created it:

- You are new, so we added a ready MCP server with zero external login.
- It gives immediate MCP usage/testing in your app.

Current local MCP tools:

- `ping`
- `utc_time`
- `market_quote` (free delayed data from Yahoo endpoint)

---

## 6) End-to-end request flow

1. User sends chat message from Electron.
2. `renderer.js` calls `POST /api/v1/chat`.
3. Backend saves user message in DB.
4. Agent decides: plain LLM response or tool call.
5. If tool = MCP, backend calls local MCP server via `/mcp`.
6. Backend stores assistant result + audit event.
7. Electron renders response.

---

## 7) How to run (beginner sequence)

1. Create virtual env and install backend deps.
2. Copy `.env.example` to `.env`.
3. Start local MCP server: `python run_mcp_server.py`
4. Start backend API: `python main.py`
5. Start desktop app from `desktop/`: `npm start`

Then test MCP:

- list tools: `GET /api/v1/tools`
- invoke:
  - `POST /api/v1/tools/mcp:local:ping` with `{"arguments":{},"approval":true}`
  - `POST /api/v1/tools/mcp:local:market_quote` with symbol argument

---

## 8) `mcp_server/main.py` line-by-line explanation

| Line | Code | Explanation |
|---|---|---|
| 1 | `from datetime import UTC, datetime` | Imports UTC-aware time utilities for `utc_time` tool output. |
| 2 | `from typing import Any` | Imports generic type marker used in return type hints. |
| 3 | *(blank)* | Visual separation between standard library and third-party imports. |
| 4 | `import httpx` | HTTP client used to call Yahoo Finance API in `market_quote`. |
| 5 | `from fastapi import FastAPI` | FastAPI app class for HTTP routes. |
| 6 | `from pydantic import BaseModel, Field` | Pydantic model + field helper for request validation defaults. |
| 7 | *(blank)* | Separation before app creation. |
| 8 | `app = FastAPI(...)` | Creates the MCP server app instance and metadata. |
| 9 | *(blank)* | Separation before schema class. |
| 10 | *(blank)* | Separation before schema class. |
| 11 | `class RPCRequest(BaseModel):` | Defines JSON-RPC request payload structure. |
| 12 | `jsonrpc: str = "2.0"` | Default protocol version expected by this server. |
| 13 | `id: str | int | None = None` | Correlation id, echoed back in responses. |
| 14 | `method: str` | Requested RPC method (`tools/list` or `tools/call`). |
| 15 | `params: dict = Field(default_factory=dict)` | Method parameters object; defaults to empty dict safely. |
| 16 | *(blank)* | End of class block spacing. |
| 17 | *(blank)* | Separation before helper function. |
| 18 | `def _rpc_result(...):` | Helper to format successful JSON-RPC response. |
| 19 | `return {..."result": result}` | Returns JSON-RPC success envelope. |
| 20 | *(blank)* | Separation between helpers. |
| 21 | *(blank)* | Separation between helpers. |
| 22 | `def _rpc_error(` | Helper signature for JSON-RPC error envelope. |
| 23 | `request_id...` | Accepts request id, error code, and message. |
| 24 | `) -> dict[str, Any]:` | Return type declaration. |
| 25 | `return {..."error": {...}}` | Returns standardized JSON-RPC error format. |
| 26 | *(blank)* | Separation before tool catalog. |
| 27 | *(blank)* | Separation before tool catalog. |
| 28 | `def _tools() -> list[dict[str, Any]]:` | Returns static list of available tools and schemas. |
| 29 | `return [` | Starts list of tool definitions. |
| 30-34 | `ping` tool object | Tool metadata: name/description/schema for no-argument health ping. |
| 35-39 | `utc_time` tool object | Tool metadata for UTC timestamp retrieval. |
| 40-49 | `market_quote` tool object | Tool metadata + schema requiring one string field `symbol`. |
| 50 | `]` | Ends tools list. |
| 51 | *(blank)* | Separation before market helper. |
| 52 | *(blank)* | Separation before market helper. |
| 53 | `async def _market_quote(symbol: str)...` | Async function that fetches external quote data. |
| 54 | `cleaned = symbol.strip().upper()` | Normalizes input symbol (trim + uppercase). |
| 55 | `if not cleaned:` | Validates non-empty symbol. |
| 56 | `raise ValueError(...)` | User-facing validation error for bad input. |
| 57 | `url = f"...{cleaned}..."` | Builds Yahoo Finance chart endpoint URL. |
| 58 | `async with httpx.AsyncClient(...)` | Opens short-lived async HTTP client with timeout + no redirects. |
| 59 | `response = await client.get(...)` | Performs HTTP GET with User-Agent header. |
| 60 | `response.raise_for_status()` | Raises exception for non-2xx response. |
| 61 | `payload = response.json()` | Parses JSON response body. |
| 62 | `try:` | Starts guarded parse of expected JSON shape. |
| 63 | `result = payload["chart"]["result"][0]` | Reads first chart result block. |
| 64 | `meta = result["meta"]` | Reads metadata section with prices/currency. |
| 65 | `except (...) as exc:` | Handles malformed response structure. |
| 66 | `raise ValueError(...) from exc` | Converts parse problems to clean user error. |
| 67 | `return {` | Starts normalized tool output object. |
| 68 | `"symbol": cleaned` | Echoes normalized symbol. |
| 69 | `"currency": meta.get("currency")` | Returns quote currency if present. |
| 70 | `"exchange": meta.get("exchangeName")` | Returns exchange label. |
| 71 | `"price": meta.get("regularMarketPrice")` | Returns latest market price. |
| 72 | `"previous_close": meta.get("previousClose")` | Returns prior close price. |
| 73 | `"market_state": meta.get("marketState")` | Returns state like OPEN/CLOSED. |
| 74 | `}` | Ends output object. |
| 75 | *(blank)* | Separation before route handlers. |
| 76 | *(blank)* | Separation before route handlers. |
| 77 | `@app.get("/health")` | Defines health-check HTTP route. |
| 78 | `def health() -> dict[str, str]:` | Handler signature and return type. |
| 79 | `return {"status": "ok"}` | Health response used by checks/monitoring. |
| 80 | *(blank)* | Separation before main MCP route. |
| 81 | *(blank)* | Separation before main MCP route. |
| 82 | `@app.post("/mcp")` | Defines single MCP RPC endpoint. |
| 83 | `async def mcp(request: RPCRequest)...` | Main JSON-RPC dispatcher entrypoint. |
| 84 | `if request.jsonrpc != "2.0":` | Rejects unsupported protocol versions. |
| 85 | `return _rpc_error(...-32600...)` | Returns JSON-RPC Invalid Request error. |
| 86 | `if request.method == "tools/list":` | Branch for tool discovery. |
| 87 | `return _rpc_result(...{"tools": _tools()})` | Returns current tool catalog. |
| 88 | `if request.method != "tools/call":` | For any non-supported method except list. |
| 89 | `return _rpc_error(...-32601...)` | Returns Method Not Found error. |
| 90 | `tool_name = request.params.get("name")` | Extracts requested tool name. |
| 91 | `arguments = request.params.get("arguments", {})` | Extracts tool arguments or empty default. |
| 92 | `if not isinstance(tool_name, str):` | Validates tool name type. |
| 93 | `return _rpc_error(...-32602...)` | Returns Invalid Params for missing/bad name. |
| 94 | `if not isinstance(arguments, dict):` | Validates args object type. |
| 95 | `return _rpc_error(...-32602...)` | Returns Invalid Params for invalid args shape. |
| 96 | *(blank)* | Separation before execution branch. |
| 97 | `try:` | Begin execution with controlled error handling. |
| 98 | `if tool_name == "ping":` | Dispatch to ping tool branch. |
| 99 | `result = {"text": "pong"}` | Ping output payload. |
| 100 | `elif tool_name == "utc_time":` | Dispatch to UTC time branch. |
| 101 | `result = {"utc": datetime.now(UTC).isoformat()}` | Generates timezone-safe ISO timestamp. |
| 102 | `elif tool_name == "market_quote":` | Dispatch to market quote branch. |
| 103 | `quote = await _market_quote(...)` | Fetches and normalizes market data. |
| 104 | `result = quote` | Sets tool result payload. |
| 105 | `else:` | Branch for unknown tool names. |
| 106 | `return _rpc_error(...-32601...)` | Returns unknown tool as Method Not Found style error. |
| 107 | `except ValueError as exc:` | Handles validation/parsing errors. |
| 108 | `return _rpc_error(...-32602...)` | Returns Invalid Params with reason. |
| 109 | `except httpx.HTTPError as exc:` | Handles network/HTTP issues from market API call. |
| 110 | `return _rpc_error(...-32001...)` | Returns server-specific upstream failure error. |
| 111 | `return _rpc_result(request.id, result)` | Sends final success response envelope. |

---

## 9) When login/access is required

- **Built-in local MCP server**: no login required.
- **External MCP servers**: may require API key/token via headers in `MCP_SERVERS_JSON`.

---

## 10) Next growth path

After you are comfortable with local MCP:

1. Add one external MCP server (market/news/db/search).
2. Add auth headers in `MCP_SERVERS_JSON`.
3. Keep `approval: true` for MCP calls.
4. Add per-tool permission policy in backend before auto-calling tools from chat.
