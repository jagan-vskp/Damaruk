# Damaruk

Damaruk is an Electron desktop assistant with a FastAPI orchestration backend,
MCP/tool integrations, and SQLite/PostgreSQL persistence.

See [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) for architecture, security boundaries,
data flow, and the delivery roadmap.
For LLM/MCP request-routing and sentiment-analysis integration details, see
[MCP_LLM_INTEGRATION.md](MCP_LLM_INTEGRATION.md).
For Google Cloud deployment steps, see
[deploy/gcp/README.md](deploy/gcp/README.md).

## MVP

- Persistent desktop conversations.
- Free local Ollama responses by default, with an explicit offline fallback.
- Safe public web fetch with `/fetch https://example.com`.
- Configured MCP discovery and explicit tool invocation.
- SQLite for local use and PostgreSQL through Docker Compose.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
python run_mcp_server.py
```

In another terminal:

```bash
source .venv/bin/activate
python main.py
```

In another terminal:

```bash
cd desktop
npm install
npm start
```

The API is available at `http://127.0.0.1:8000`; interactive API docs are at
`http://127.0.0.1:8000/docs`.

## Local MCP server (already included)

No login or API key is required for the bundled local MCP server. It exposes:

- `mcp:local:ping`
- `mcp:local:utc_time`
- `mcp:local:market_quote` (free delayed quote from Yahoo Finance)
- `mcp:local:market_news_sentiment` (live news headlines + simple sentiment score)

Quick verification:

```bash
curl http://127.0.0.1:8000/api/v1/tools
```

Invoke an MCP tool through your backend:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/tools/mcp:local:market_quote" \
  -H "Content-Type: application/json" \
  -d '{"arguments":{"symbol":"AAPL"},"approval":true}'
```

`approval: true` is required for MCP tools by design.

### MCP from UI chat (auto-routing)

The chat endpoint now auto-routes common prompts to MCP tools:

- “google stock price” → `mcp:local:market_quote` (`GOOG`)
- “sentiment on tesla news” → `mcp:local:market_news_sentiment`

So you can use MCP directly from the app chat without manually calling `/api/v1/tools`.

## Run with Docker

```bash
docker compose up --build
```

This starts PostgreSQL, FastAPI (`:8000`), and the bundled MCP server (`:9000`).
Start the Electron app separately.

## Optional integrations

The app defaults to the free local [Ollama](https://ollama.com) model
`mistral:latest`.

```bash
ollama serve
ollama pull mistral
```

An OpenAI-compatible provider can replace it. Copy `.env.example` to `.env` and
set:

- `LLM_BASE_URL`, `LLM_API_KEY`, and `LLM_MODEL`.
- `MCP_SERVERS_JSON` when adding extra MCP servers, for example:

```json
{
  "local": {
    "url": "http://127.0.0.1:9000/mcp",
    "headers": {}
  }
}
```

MCP examples may reach a loopback server through the MCP gateway while ordinary
web retrieval blocks private addresses.

MCP servers provide tools; they do not usually provide the conversational model.
Damaruk uses Ollama for reasoning and can call approved MCP tools for additional
capabilities.

## Test

```bash
pytest -q backend/tests
cd desktop && npm run check
```
