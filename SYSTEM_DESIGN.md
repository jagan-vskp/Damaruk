# Damaruk System Design

## 1. Purpose

Damaruk is a desktop research and task assistant. A user asks a question in the
Electron client, and an agent orchestrator decides whether to answer directly or
call an approved tool. The MCP layer exposes local or remote capabilities without
coupling the agent to a specific integration.

The MVP is deliberately provider-neutral: conversations persist without external
services, web retrieval and MCP calls are explicit, and an OpenAI-compatible
language-model endpoint can be configured later.

## 2. Goals and non-goals

### Goals

- Desktop client for Windows, macOS, and Linux.
- Query orchestration across the model, web, MCP servers, and registered tools.
- Durable PostgreSQL storage with SQLite for local/offline-first operation.
- Visible tool calls and failures; no silent fallback.
- Containerized backend and database.
- Secure extension boundary for third-party MCP servers.

### MVP non-goals

- Autonomous long-running agents.
- Arbitrary shell execution from prompts.
- Multi-user organizations, billing, and collaboration.
- Fine-tuning, RAG at scale, or distributed job processing.

## 3. Architecture

```mermaid
flowchart LR
    U[User] --> E[Electron Renderer]
    E -->|localhost HTTP + SSE-ready API| B[FastAPI Backend]
    B --> A[Agent Orchestrator]
    A --> P[Optional LLM Provider]
    A --> R[Tool Router]
    R --> W[Allowlisted Web Fetch]
    R --> M[MCP Gateway]
    M --> MS1[Local MCP Server]
    M --> MS2[Remote MCP Server]
    B -->|default desktop mode| SQ[(SQLite)]
    B -->|container/server mode| PG[(PostgreSQL)]
    B --> O[Structured Logs and Audit Events]
```

### Runtime boundaries

1. **Electron main process** owns the BrowserWindow lifecycle. It does not expose
   Node.js primitives to the renderer.
2. **Electron renderer** contains the UI. It talks to the local FastAPI service
   over `http://127.0.0.1:8000`.
3. **FastAPI** owns validation, persistence, agent execution, and tool permissions.
4. **Tool adapters** normalize invocation and output. They cannot be called
   directly by the renderer.
5. **SQLite/PostgreSQL** are selected by `DATABASE_URL`; their tables are kept in
   the same SQLAlchemy schema.

## 4. Query lifecycle

```mermaid
sequenceDiagram
    participant UI as Electron
    participant API as FastAPI
    participant Agent as Orchestrator
    participant Tool as Tool Gateway
    participant DB as Database

    UI->>API: POST /api/v1/chat
    API->>DB: Create/resolve conversation
    API->>DB: Persist user message
    API->>Agent: Resolve(query, context)
    Agent->>Agent: Parse intent and select permitted tool
    opt Tool required
        Agent->>Tool: Invoke tool with validated input
        Tool-->>Agent: Structured result or typed error
    end
    Agent->>DB: Persist assistant answer and tool events
    Agent-->>API: Answer
    API-->>UI: 200 response
```

The MVP executes tools synchronously. The evolved design should return a task ID,
stream status over SSE, and run multi-step plans in a bounded worker queue.

## 5. Backend modules

```text
backend/app/
  main.py             HTTP application and endpoints
  config.py           environment-based settings
  database.py         SQLAlchemy engine/session and schema initialization
  models.py           conversations, messages, audit events
  schemas.py          API contracts
  agent.py            planning and answer orchestration
  tools.py            tool registry plus web adapter
  mcp.py              MCP JSON-RPC discovery and invocation
```

### API (MVP)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Process and database readiness |
| `GET` | `/api/v1/conversations` | List recent conversations |
| `POST` | `/api/v1/conversations` | Create a conversation |
| `GET` | `/api/v1/conversations/{id}` | Read messages for a conversation |
| `POST` | `/api/v1/chat` | Resolve a user query |
| `GET` | `/api/v1/tools` | List permitted tools and MCP availability |
| `POST` | `/api/v1/tools/{name}` | Invoke an explicitly approved tool |

### Agent behavior

The orchestrator uses a bounded protocol:

1. validate request and conversation;
2. choose at most one tool per MVP turn;
3. validate tool arguments with a JSON Schema;
4. execute under timeout and output-size limits;
5. persist user, tool, and assistant events;
6. return a structured answer.

An LLM request must use explicit system/tool contracts, with no provider
credentials ever persisted in messages. The MVP defaults to a free local Ollama
model through its OpenAI-compatible endpoint. A deterministic fallback is used
when Ollama or another provider is unavailable so the application remains locally
usable. MCP is the tool protocol; it does not replace the conversational model.

## 6. Tool and MCP design

MCP servers are configured in `MCP_SERVERS_JSON`. The client uses JSON-RPC
`tools/list` and `tools/call`, with per-server timeouts. MCP tools are published to
the application as `mcp:<server>:<tool>`.

The repository includes a starter local MCP server (`mcp_server/main.py`) so
new users can run MCP without credentials and then add external servers later.

Each registry entry has:

- stable name and description;
- JSON input schema;
- permission class (`read-only`, `network`, or `mutating`);
- timeout and maximum response size;
- audit policy.

The MVP enables only the `web.fetch` read-only integration and configured MCP
tools. Mutating tools must require an explicit UI confirmation before invocation.
Production MCP integrations should run in a process/container sandbox and use a
short-lived, scoped credential.

## 7. Data model

```mermaid
erDiagram
    CONVERSATIONS ||--o{ MESSAGES : contains
    CONVERSATIONS ||--o{ AUDIT_EVENTS : records
    CONVERSATIONS {
        uuid id PK
        text title
        timestamp created_at
        timestamp updated_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        text role
        text content
        json metadata
        timestamp created_at
    }
    AUDIT_EVENTS {
        uuid id PK
        uuid conversation_id FK
        text tool_name
        text status
        json details
        timestamp created_at
    }
```

SQLite is the desktop source of truth. PostgreSQL is used by the containerized
or multi-instance deployment. Synchronization is intentionally outside the MVP:
production sync requires conflict-aware conversation IDs, encrypted transport,
and per-device revisions.

## 8. Security

- Electron `contextIsolation` and sandboxing are enabled; Node integration is
  disabled in the renderer. A narrow preload API is exposed.
- API CORS allows the configured local UI origin and Electron's opaque `file://`
  origin. The API is loopback-bound by default; deployment ingress must not expose
  this development exception publicly.
- Web fetch blocks localhost, private, link-local, and reserved networks to reduce
  SSRF exposure. Redirects are checked before content is consumed.
- HTTP requests have connection, read, response-size, and total-timeout limits.
- Secrets come from environment variables or the operating-system keychain; they
  must never be stored in SQLite or logs.
- Tool inputs and outputs are length-limited, structured, and audited.
- MCP tools are disabled unless explicitly configured. Mutating capabilities need
  user approval.
- Production ingress terminates TLS, authenticates users, and rate-limits each
  identity/device.

## 9. Deployment

```mermaid
flowchart TB
    Electron[Desktop package] -->|loopback| LocalAPI[FastAPI process]
    LocalAPI --> SQLite[(app data / SQLite)]
    Compose[Docker Compose] --> API[FastAPI container]
    API --> PostgreSQL[(PostgreSQL volume)]
    Future[Production] --> Gateway[API Gateway + Auth]
    Gateway --> Workers[Agent/API replicas]
    Workers --> Queue[Task queue]
    Workers --> ManagedPG[(Managed PostgreSQL)]
```

`docker compose up --build` starts FastAPI and PostgreSQL. The desktop can either
target that service or run its own local FastAPI process with SQLite.

## 10. Reliability and observability

- Health endpoint verifies both process state and database connectivity.
- Every agent/tool event receives an audit record and request correlation ID.
- Tool calls use bounded retries only for idempotent network failures.
- `CREATE`/write APIs are idempotent in the future through request keys.
- The production target should expose latency, token use, tool success rate,
  timeout rate, and queue depth through OpenTelemetry.

## 11. MVP delivery plan

### Phase 1: usable desktop

- Electron chat UI and secure preload bridge.
- FastAPI conversations and chat endpoints.
- SQLite default; PostgreSQL under Docker Compose.
- Deterministic local answers plus `/fetch <url>`.
- MCP configuration, discovery, and audited explicit invocation.

### Phase 2: model and streaming

- OpenAI-compatible and local model adapters.
- SSE token/status streaming.
- Policy approval prompts and cancellation.
- Tool result citations and richer message metadata.

### Phase 3: production

- Authentication, encrypted device sync, background workers, and Redis queue.
- Sandboxed MCP execution and plugin signing.
- Observability, backups, migrations, and multi-device conflict resolution.

## 12. Key tradeoffs

| Decision | Benefit | Tradeoff |
|---|---|---|
| SQLite desktop / PostgreSQL server | Offline and zero-setup MVP | No automatic data sync |
| Generic MCP JSON-RPC adapter | Simple, provider-neutral integration | Server capabilities evolve independently |
| Synchronous MVP calls | Easy debugging and deterministic persistence | Long calls block one request |
| Explicit web/MCP invocation | Lower prompt-injection and permission risk | Less autonomous initial experience |
| OpenAI-compatible API contract | Broad model compatibility | Provider-specific features remain adapters |

## 13. Definition of MVP done

A clean machine can install backend and desktop dependencies, start FastAPI, open
Electron, create a conversation, receive an answer, fetch an allowed public URL,
list configured MCP tools, and persist/reload history. The same backend starts
against SQLite by default and PostgreSQL through Docker Compose.
