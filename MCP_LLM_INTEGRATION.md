# Damaruk: UI → LLM/MCP Integration Documentation

This document explains:

1. how the UI sends prompts,
2. how the backend chooses LLM vs MCP,
3. how MCP was added to the app,
4. how sentiment analysis is now triggered from normal chat prompts.

---

## 1) End-to-end flow at a glance

```mermaid
flowchart LR
  UI[Electron UI] -->|POST /api/v1/chat| API[FastAPI backend]
  API --> Planner[AgentOrchestrator.plan]
  Planner -->|if tool matched| MCPPath[MCP tool execution]
  Planner -->|if no tool matched| LLMPath[LLM response via Ollama/OpenAI-compatible API]
  MCPPath --> API
  LLMPath --> API
  API --> DB[(SQLite/PostgreSQL)]
  API --> UI
```

Important: the UI does **not** call LLM or MCP directly.  
The UI always calls **`POST /api/v1/chat`**, and the backend decides the path.

---

## 2) How UI sends prompts

File: `desktop/src/renderer.js`

- User enters prompt in textarea.
- On submit, renderer calls:

```http
POST /api/v1/chat
Content-Type: application/json

{
  "message": "<user prompt>",
  "conversation_id": "<optional>"
}
```

This call is made by:

```js
api("/api/v1/chat", {
  method: "POST",
  body: JSON.stringify({ message: text, conversation_id: activeConversation }),
});
```

---

## 3) Backend routing logic (LLM vs MCP)

File: `backend/app/main.py`

Main chat endpoint:

- saves user message,
- calls `agent.plan(payload.message)`,
- if a tool is returned, executes tool,
- otherwise calls `agent.answer_without_tool(...)` (LLM/fallback path).

Core decision block:

```python
tool_name, tool_arguments = agent.plan(payload.message)
if tool_name:
    tool_result = await execute_tool(tool_name, tool_arguments)  # MCP/web tool path
else:
    answer, metadata = await agent.answer_without_tool(...)      # LLM path
```

### Does UI call LLM before MCP?

Not exactly. Current behavior is:

- **MCP first only when prompt matches known tool patterns**
- **LLM otherwise**

So the app is not “LLM then MCP” in sequence for every prompt.  
It is a planner-based branch: **MCP-or-LLM** per request.

---

## 4) How MCP was added

### 4.1 MCP client side in backend

File: `backend/app/mcp.py`

- Reads `MCP_SERVERS_JSON` from config.
- Uses JSON-RPC:
  - `tools/list` for discovery
  - `tools/call` for execution
- Exposes MCP tools in app as:
  - `mcp:<server_name>:<tool_name>`

### 4.2 MCP server configuration

File: `.env` / `.env.example`

```env
MCP_SERVERS_JSON={"local":{"url":"http://127.0.0.1:9000/mcp","headers":{}}}
```

### 4.3 Local MCP server implementation

Files:

- `mcp_server/main.py`
- `run_mcp_server.py`

Local MCP server exposes:

- `ping`
- `utc_time`
- `market_quote`
- `market_news_sentiment`

### 4.4 MCP access endpoints

File: `backend/app/main.py`

- `GET /api/v1/tools` → shows available built-in + MCP tools
- `POST /api/v1/tools/{name}` → explicit tool invocation
- MCP tool invocation requires `approval: true`.

---

## 5) Prompt-to-MCP integration for live market/news data

File: `backend/app/agent.py`

`plan(...)` returns an `AgentPlan` containing:

- the recognized intent;
- the selected route (`llm`, `mcp_tool`, or `web_tool`);
- zero or more typed `ToolCall` objects;
- a human-readable reason for the routing choice.

The planner currently uses deterministic structured rules for:

- `"stock price"`, `"share price"`, `"quote"`, `"price of"`  
  → route to `mcp:local:market_quote`
- `"sentiment"`, `"news about"`, `"market news"`, `"analyze news"`  
  → route to `mcp:local:market_news_sentiment`

Examples:

- `google stock price` → symbol mapped to `GOOG` → MCP quote tool
- `do sentiment analysis on tesla news` → MCP news sentiment tool

Tool calls are executed by `backend/app/tool_registry.py`. Before each call, the
registry:

1. finds the local or discovered MCP tool definition;
2. validates arguments against its published JSON Schema;
3. enforces a total tool timeout;
4. rejects unknown tool names.

The backend also enforces a maximum number of tool calls per request. This creates
a bounded foundation for future multi-step or LLM-generated tool plans.

---

## 6) Sentiment-analysis pipeline

File: `mcp_server/main.py` (`market_news_sentiment` tool)

Pipeline:

1. takes a `query` (for example: `tesla news`),
2. fetches live Google News RSS results,
3. extracts top headlines,
4. computes simple lexical sentiment score:
   - positive keywords increase score,
   - negative keywords decrease score,
5. returns:
   - `sentiment_score`
   - `sentiment_label` (`positive`/`neutral`/`negative`)
   - scored headline list.

This gives live-source sentiment from MCP while keeping chat UX simple.

---

## 7) Runtime sequence for sentiment prompt

User prompt:

`do sentiment analysis on tesla news`

Sequence:

1. UI sends `/api/v1/chat`.
2. Backend planner matches sentiment keywords.
3. Backend executes `mcp:local:market_news_sentiment`.
4. MCP server fetches RSS + computes sentiment.
5. Backend returns tool result as assistant response.
6. Conversation + audit event are persisted in DB.

---

## 8) How to verify quickly

1. Start MCP server:
   ```bash
   python run_mcp_server.py
   ```
2. Start backend:
   ```bash
   python main.py
   ```
3. Start UI:
   ```bash
   cd desktop
   npm start
   ```
4. In chat, ask:
   - `google stock price`
   - `do sentiment analysis on tesla news`

If routing works, responses include MCP tool result output.

---

## 9) Key files reference

- UI prompt call: `desktop/src/renderer.js`
- Chat endpoint + tool execution: `backend/app/main.py`
- Prompt planner/rules: `backend/app/agent.py`
- MCP gateway client: `backend/app/mcp.py`
- Local MCP tools + sentiment logic: `mcp_server/main.py`
- Env config: `.env.example`
