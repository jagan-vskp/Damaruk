# Damaruk Project Status

## Current local state

The repository has a working vertical slice:

- [x] Electron desktop chat interface.
- [x] FastAPI backend and `/api/v1/chat`.
- [x] SQLite conversation persistence.
- [x] PostgreSQL Docker Compose configuration.
- [x] Ollama/OpenAI-compatible local LLM integration.
- [x] Local MCP client with `tools/list` and `tools/call`.
- [x] Bundled local MCP server.
- [x] MCP tools for health, UTC time, market quote, and headline sentiment.
- [x] Automatic chat routing for stock-price and news-sentiment prompts.
- [x] Audit records for tool execution.
- [x] Backend and MCP tests.
- [x] System design, beginner guide, and MCP integration documentation.
- [x] Long-term roadmap stored in `AGENTIC_MCP_TODO.md`.

## What is still MVP-level

- Current MCP routing uses deterministic keyword/regex matching.
- News sentiment classifies headlines with keyword scoring only.
- News results require better date, publisher, freshness, and citation metadata.
- The Electron UI does not yet show source, MCP trace, or agent-progress details.
- MCP tool inputs are not fully JSON-Schema-validated centrally.
- There is no web-search provider integration yet.
- There is no RAG/vector retrieval yet.
- There is no deployment environment for the local Ollama model in this cloud plan.
- There is no authentication, so the backend is local-only.

## Immediate next work

1. Add CI and repository automation.
2. Add structured intent/tool routing and schema validation.
3. Add trace/source/tool metadata to the UI.
4. Add a real web-search provider and citations.
5. Add a dedicated sentiment model/service.
6. Add RAG and a selected vector store.
7. Add authentication before exposing the app publicly.
8. Deploy a first cloud version with a managed database and secure secrets.

## Cloud deployment boundary

The first cloud deployment should contain the FastAPI backend, bundled MCP server, and managed PostgreSQL. The Electron application remains on the user's computer. A local Ollama endpoint cannot be reached from the cloud; select one of these before production:

- self-host Ollama on a GPU VM;
- replace Ollama with a hosted model endpoint;
- keep chat fully local and deploy only optional services.
