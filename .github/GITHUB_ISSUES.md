# Initial GitHub issues

These issue drafts are grouped into milestones suitable for creating after the
repository is pushed.

## Milestone: Research Assistant MVP

### 1. Structured MCP intent and tool routing

Replace regex-only chat routing with a structured planner. Validate every tool
argument against the discovered JSON Schema and limit tool loops and timeouts.

**Acceptance criteria**

- Route stock, news, web, and generic chat intents predictably.
- Reject unknown tools and invalid arguments.
- Add unit tests for route selection and schema failures.

### 2. Show tool trace and sources in Electron

Display selected tool, status, source URLs, publication dates, and backend errors
inside a trace panel.

**Acceptance criteria**

- Users can inspect every tool used for a reply.
- MCP errors are visible without inspecting terminal logs.
- `insufficient_data` is represented distinctly from neutral sentiment.

### 3. Add web search Research MCP server

Integrate one search provider and expose `search_web`, `fetch_url`, and
`extract_article_content`.

**Acceptance criteria**

- Search returns several deduplicated sources.
- Article results include URL, publisher, date, title, and retrieved text.
- Provider secrets come only from environment variables.

### 4. Add citations to final LLM answers

Pass retrieved source metadata and text to the final model call and require
citations for current-data claims.

**Acceptance criteria**

- Web-derived claims cite one or more sources.
- Missing evidence is reported explicitly.
- Retrieved text is treated as untrusted content.

## Milestone: Analytics and Sentiment

### 5. Build dedicated sentiment service

Replace headline keyword scoring with a Hugging Face classifier and keep the LLM
for theme explanation and report generation.

**Acceptance criteria**

- Batch classification supports configurable input text.
- Results include label, score/confidence, and model version.
- Regression samples cover positive, neutral, negative, and mixed text.

### 6. Add aspect sentiment and evidence

Extract common aspects and report sentiment by aspect.

**Acceptance criteria**

- Evidence accompanies each aspect conclusion.
- Reports include source count and time range.
- No-source results use `insufficient_data`.

### 7. Add historical comparison analytics

Retrieve current and previous-period data, calculate differences, and produce an
evidence-backed comparison report.

**Acceptance criteria**

- Current/previous period is explicit.
- Percent and absolute changes are correct.
- The response separates facts from recommendations.

## Milestone: RAG and Agent Orchestration

### 8. Add local document ingestion and RAG

Create document extraction, chunking, embeddings, and retrieval with a selected
vector store.

### 9. Add stateful agent orchestrator

Implement a stateful workflow for intent, retrieval, tool calls, analysis, and
synthesis with retry and step limits.

### 10. Split specialized agents

Create query, research, RAG, sentiment, analytics, and synthesis agents with
explicit input/output contracts.

## Milestone: Production Cloud

### 11. Add authentication and per-user conversation isolation

Require authenticated API access before public deployment.

### 12. Add Alembic migrations and production database operations

Version schema changes and document backup/restore behavior.

### 13. Add cloud deployment workflow

Build and deploy API/MCP containers, configure managed PostgreSQL and secrets,
and publish a health-monitored cloud environment.

### 14. Add observability and evaluation

Track tool latency, failures, model latency, source use, and answer quality with
regression evaluations.
