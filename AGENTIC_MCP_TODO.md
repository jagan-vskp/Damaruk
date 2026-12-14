# Agentic MCP Architecture — Product TODO

Source requirements: [Shared ChatGPT conversation](https://chatgpt.com/share/6b1e6c3f-4e44-83ee-b4d9-5c011373d9ca)

## Product goal

Build Damaruk as an **agentic AI desktop application** that can:

1. answer questions with a local LLM;
2. research current information from the internet;
3. retrieve information from multiple data sources;
4. perform sentiment analysis on customer feedback, emails, documents, and news;
5. analyze findings, compare evidence, and provide meaningful conclusions;
6. execute approved actions through tools and APIs;
7. use MCP so new tools and data sources can be added without changing the core UI.


The target architecture uses:

- **LLM as the brain** for understanding, synthesis, and response generation.
- **MCP as the communication/tool layer**, not as the reasoning engine.
- **RAG as the knowledge-retrieval layer**.
- **Search APIs as external research providers**.
- **A dedicated sentiment model/service** for classification.
- **An agent orchestrator** to decide which capabilities are used and in what order.

## Status legend

- `[x]` complete in the current MVP
- `[~]` partially implemented
- `[ ]` not implemented yet

---

## Phase 0 — Shared foundation

- [x] Create the Damaruk project.
- [x] Add an Electron desktop application.
- [x] Add a FastAPI backend.
- [x] Add SQLite for local persistence.
- [x] Add PostgreSQL and Docker Compose support.
- [x] Add a local Ollama-based LLM configuration.
- [x] Persist conversations and messages.
- [x] Add API request and error handling in the desktop UI.
- [ ] Add authentication for non-local deployments.
- [ ] Add automated migrations for production schema changes.
- [ ] Add centralized structured logging and request correlation IDs.

**Acceptance criteria:** the project runs locally, persists conversations, and has a single documented request path from Electron to FastAPI.

---

## Phase 1 — LLM response path

- [x] Send UI prompts through `POST /api/v1/chat`.
- [x] Call an OpenAI-compatible local model through Ollama.
- [x] Include recent conversation context in model calls.
- [x] Return a deterministic fallback when the LLM is unavailable.
- [ ] Stream model tokens to the UI.
- [ ] Allow the user to choose an installed model.
- [ ] Show model name, latency, and errors in the UI.
- [ ] Add prompt templates for Q&A, comparison, extraction, and analysis.
- [ ] Add retry handling for safe temporary model failures.
- [ ] Add cancellation for a running response.
- [ ] Ensure the LLM analyzes structured tool evidence rather than inventing missing live data.
- [ ] Send citations and source metadata to the final response prompt.

**Acceptance criteria:** a normal chat prompt uses the configured LLM unless the planner selects an approved tool; model responses include visible execution metadata.

---

## Phase 2 — Research and current web data

- [x] Add a safe public `web.fetch` tool.
- [x] Block localhost/private-network fetches to reduce SSRF risk.
- [x] Limit redirects, response size, and accepted content types.
- [ ] Replace query-only regex routing with an intent planner.
- [ ] Add search as well as direct URL retrieval.
- [ ] Support multiple search results for one query.
- [ ] Extract article title, publisher, date, and main text.
- [ ] Deduplicate repeated articles and syndicated reports.
- [ ] Show source citations with every web-derived claim.
- [ ] Add domain allow/deny configuration.
- [ ] Record retrieval time, source URL, and response status.
- [ ] Clearly distinguish current findings from LLM prior knowledge.
- [ ] Integrate a real search provider through a service or Research MCP server:
  - [ ] Tavily;
  - [ ] Brave Search;
  - [ ] Bing Search; or
  - [ ] SerpAPI.
- [ ] If an MCP Research Server is used, expose at least:
  - [ ] `search_web(query, date_range)`;
  - [ ] `fetch_url(url)`;
  - [ ] `extract_article_content(url)`.

**Acceptance criteria:** asking for current information returns dated, cited results from real sources, rather than relying only on the model's training data.

---

## Phase 3 — Multiple data sources

- [x] Add a generic MCP client gateway.
- [x] Read MCP servers from `MCP_SERVERS_JSON`.
- [x] Discover tools through MCP `tools/list`.
- [x] Invoke tools through MCP `tools/call`.
- [~] Connect one bundled local MCP server.
- [ ] Add a market-data connector with documented freshness/usage limits.
- [ ] Add an email connector.
- [ ] Add a document/file connector.
- [ ] Add a customer-review connector.
- [ ] Add a database connector.
- [ ] Add a web-search connector.
- [ ] Normalize results from all connectors into one source-document format.
- [ ] Add connector health status to the UI.
- [ ] Support encrypted credentials for remote connectors.
- [ ] Add per-tool connection timeout and response-size configuration.
- [ ] Clarify where each MCP server obtains data; MCP itself does not provide the data.
- [ ] Define the source integration behind every MCP server:
  - [ ] internet/search API for research;
  - [ ] PostgreSQL/MySQL/Redis/MongoDB for databases;
  - [ ] PDF/Word/Excel/SharePoint/Drive/local folders for documents;
  - [ ] Python analytics, Pandas, PySpark, BI, or internal APIs for analytics.

**Acceptance criteria:** the same agent can retrieve relevant evidence from web, files, email, databases, and market/news connectors through a consistent tool contract.

---

## Phase 4 — MCP server and tool architecture

- [x] Add a runnable local MCP server.
- [x] Add `ping`, `utc_time`, `market_quote`, and `market_news_sentiment` tools.
- [x] Expose MCP tools through `GET /api/v1/tools`.
- [x] Require explicit approval for direct MCP invocation.
- [x] Audit successful and failed tool calls.
- [ ] Add JSON Schema validation before every MCP invocation.
- [ ] Preserve MCP tool permissions (`read-only`, `network`, `mutating`).
- [ ] Define user approval for mutating tools.
- [ ] Auto-reconnect and health-check MCP servers.
- [ ] Handle a single MCP server being unavailable without hiding the failure.
- [ ] Add server-level allowlists and optional authentication headers.
- [ ] Add MCP integration tests for malformed and timed-out responses.
- [ ] Add a UI for enabling/disabling MCP servers and tools.
- [ ] Document how to install and configure third-party MCP servers.
- [ ] Document and enforce MCP responsibilities:
  - [ ] **MCP Host** — Damaruk application;
  - [ ] **MCP Client** — FastAPI tool integration gateway;
  - [ ] **MCP Server** — service exposing tools, resources, and prompts.
- [ ] Support all relevant MCP capability categories:
  - [ ] tools: executable functions;
  - [ ] resources: schemas, documentation, configuration, and contextual data;
  - [ ] prompts: reusable analysis and research templates.
- [ ] Keep provider credentials outside MCP tool descriptions and prompts.
- [ ] Use direct Python service integration when MCP adds no reuse/interoperability benefit.

**Acceptance criteria:** a user can inspect available MCP tools, understand what each tool can do, approve sensitive calls, and receive explicit success/error details.

---

## Phase 5 — Prompt-to-tool routing

- [x] Route stock-price phrases to `market_quote`.
- [x] Route sentiment/news phrases to `market_news_sentiment`.
- [x] Route `/fetch <url>` to the web-fetch tool.
- [x] Return routing decisions in structured form instead of relying only on regex.
- [ ] Let the LLM select from MCP tool definitions.
- [~] Validate tool arguments against discovered JSON Schema (chat/direct calls complete; LLM-generated calls pending).
- [x] Limit tool-loop depth and total execution time.
- [ ] Support multi-step plans.
- [ ] Require confirmation before mutating tools or sensitive searches.
- [ ] Show the selected tool and arguments in the UI.
- [ ] Let the user retry, stop, or continue a tool plan.
- [ ] Replace the current keyword/regex planner with a stateful orchestrator.
- [ ] Evaluate LangGraph for:
  - [ ] conditional tool selection;
  - [ ] multiple tools per task;
  - [ ] passing results between steps;
  - [ ] retries and failure handling;
  - [ ] persisted workflow state;
  - [ ] deciding when enough research has been gathered.

**Acceptance criteria:** a natural-language request can select the correct tool, while unknown or unsafe tool requests are rejected or routed to the user for clarification.

### Example routes

| User prompt | Intended route |
|---|---|
| `What is Google's current stock price?` | Market quote MCP tool |
| `Analyze sentiment around Tesla news today` | News retrieval + sentiment pipeline |
| `Compare reviews in these files` | Local document MCP tools + sentiment pipeline |
| `What does our support email say about refunds?` | Email connector + retrieval + analysis |
| `Create a support task for this issue` | Mutating connector after user approval |

---

## Phase 6 — Sentiment analysis

- [x] Fetch headlines from a live news source.
- [x] Compute a basic positive/neutral/negative headline score.
- [x] Return scored headlines and an aggregate label.
- [ ] Replace headline-only keyword scoring with a suitable model/classifier.
- [ ] Analyze article text, not just article titles.
- [ ] Distinguish sentiment toward different companies/topics inside one article.
- [ ] Support sentiment for:
  - [ ] customer reviews
  - [ ] emails
  - [ ] support tickets
  - [ ] survey responses
  - [ ] documents
  - [ ] news articles
- [ ] Return positive, neutral, negative, and mixed/aspect labels.
- [ ] Extract complaint themes and intent.
- [ ] Show evidence for each sentiment conclusion.
- [ ] Show score, confidence, source count, and time range.
- [ ] Handle “no data” as `insufficient_data` rather than an incorrect neutral score.
- [ ] Avoid treating generic phrases as meaningful search queries.
- [ ] Add evaluation samples and regression tests.
- [ ] Add a dedicated sentiment service instead of depending only on the Ollama chat model.
- [ ] Use a Hugging Face Transformers classifier for large-volume classification.
- [ ] Evaluate multilingual models for English, Hindi, and Telugu data.
- [ ] Add an optional fine-tuned model for domain-specific feedback.
- [ ] Use the hybrid pipeline:
  - [ ] preprocess and deduplicate feedback;
  - [ ] detect language;
  - [ ] classify sentiment in batches;
  - [ ] use the LLM to explain causes and themes;
  - [ ] aggregate counts, percentages, trends, and aspect sentiment.
- [ ] Add aspect-based outputs such as:
  - [ ] application performance;
  - [ ] customer support;
  - [ ] payment processing;
  - [ ] ease of use.
- [ ] Avoid sending thousands of raw records to the LLM; aggregate and retrieve representative samples.

**Acceptance criteria:** sentiment output must contain evidence, source count, confidence, and data freshness; zero source results must never be presented as neutral sentiment.

---

## Phase 7 — Retrieval and research agent

- [ ] Add a clear separation between:
  - [ ] retrieval/search agent;
  - [ ] analysis/sentiment agent;
  - [ ] final answer/synthesis agent.
- [ ] Build a retrieval pipeline that chunks and normalizes source content.
- [ ] Add embeddings and a local/hosted vector store.
- [ ] Rank sources by relevance and freshness.
- [ ] Cite each supporting sentence with a source.
- [ ] Detect conflicting information across sources.
- [ ] Produce a research summary with:
  - [ ] key facts;
  - [ ] sentiment;
  - [ ] disagreements;
  - [ ] confidence;
  - [ ] assumptions;
  - [ ] recommended next steps.
- [ ] Create explicit specialized agents:
  - [ ] Query/intent agent;
  - [ ] Research agent;
  - [ ] RAG agent;
  - [ ] Sentiment agent;
  - [ ] Analytics/comparison agent;
  - [ ] Synthesis/report agent.
- [ ] Add a vector store using one initially selected backend:
  - [ ] FAISS for simple local MVP;
  - [ ] PGVector for PostgreSQL consolidation;
  - [ ] Redis for production-oriented indexed retrieval.
- [ ] Add RAG ingestion for internal documents and knowledge bases.

**Acceptance criteria:** a research answer explains what was found, from where, how recent it is, and whether sources agree.

---

## Phase 8 — Intelligent analysis, recommendations, and actions

- [ ] Generate concise conclusions from gathered evidence.
- [ ] Compare options with weighted criteria.
- [ ] Identify business/customer risks.
- [ ] Suggest prioritized recommendations.
- [ ] Add confidence levels to conclusions.
- [ ] Separate observed facts, inference, and recommendations.
- [ ] Support follow-up questions against the same evidence set.
- [ ] Add approval-controlled actions:
  - [ ] create task/ticket;
  - [ ] draft email;
  - [ ] write a report;
  - [ ] update a CRM record;
  - [ ] trigger an internal API.
- [ ] Add an audit record before and after every action.

**Acceptance criteria:** the app can turn retrieved information into explainable recommendations, while mutating actions require explicit user confirmation.

---

## Phase 9 — Specialized AI pipelines

- [ ] Add a pipeline registry rather than one universal prompt.
- [ ] Add dedicated pipelines for:
  - [ ] general Q&A;
  - [ ] current web research;
  - [ ] market/news analysis;
  - [ ] customer feedback sentiment;
  - [ ] email/document analysis;
  - [ ] comparison and decision support;
  - [ ] action planning and approval.
- [ ] Route each query to the most suitable pipeline.
- [ ] Support pipeline-specific tools and prompts.
- [ ] Add evaluation cases for each pipeline.

**Acceptance criteria:** specialized tasks use purpose-built steps and tools instead of sending every query through the same generic prompt.

---

## Phase 10 — Desktop UX

- [ ] Add a “Sources” panel with links and timestamps.
- [ ] Add a “Tools used” panel.
- [ ] Show MCP server health.
- [ ] Show approval dialogs before mutating or sensitive tool calls.
- [ ] Show live agent progress (searching, retrieving, analyzing, synthesizing).
- [ ] Add streaming answers.
- [ ] Add cancel/retry buttons.
- [ ] Add source-document and citation preview.
- [ ] Add sentiment summary cards/charts.
- [ ] Add conversation export.
- [ ] Add settings for LLM, MCP servers, data sources, and privacy.
- [ ] Display report charts for sentiment counts, trends, and historical comparison.
- [ ] Display source references and publication dates beside claims.
- [ ] Let the user inspect the agent plan before sensitive execution.

**Acceptance criteria:** a user can understand what the agent is doing, which tools it used, where evidence came from, and why a conclusion was produced.

---

## Phase 11 — Security, privacy, and quality

- [ ] Add user/device authentication.
- [ ] Store secrets in a secure vault/keychain.
- [ ] Encrypt sensitive local data at rest.
- [ ] Add least-privilege tool policies.
- [ ] Add prompt-injection protections for retrieved content.
- [ ] Mark all web/MCP/document content as untrusted.
- [ ] Sanitize and label external content in prompts.
- [ ] Add audit export and retention settings.
- [ ] Add evaluation and golden test datasets.
- [ ] Test source freshness, citation accuracy, tool selection, and sentiment accuracy.
- [ ] Use read-only credentials for research/database tools.
- [ ] Restrict database MCP tools to approved parameterized queries.
- [ ] Require authorization per MCP server and per tool class.
- [ ] Require explicit confirmation for write operations and external actions.
- [ ] Monitor:
  - [ ] tool execution time;
  - [ ] LLM latency and token usage;
  - [ ] search/provider failures;
  - [ ] sentiment-model accuracy;
  - [ ] source usage for every response.
- [ ] Add OpenTelemetry or Langfuse after the local observability baseline works.

**Acceptance criteria:** retrieved content cannot silently trigger tool actions, secrets never appear in messages/logs, and every sensitive action is authorized and auditable.

---

## Recommended implementation order

1. **Phase 1 — Intelligent research assistant**
   - retain the existing Ollama/local LLM;
   - add the stateful orchestrator;
   - add Research MCP and existing RAG/retrieval support;
   - generate answers with source references.
2. **Phase 2 — Analytics and sentiment assistant**
   - add a dedicated Hugging Face sentiment service;
   - add database/analytics tools;
   - classify customer feedback;
   - compare periods and generate charts/reports.
3. **Phase 3 — Autonomous agentic assistant**
   - add specialized agents and multiple MCP servers;
   - support conditional multi-step workflows;
   - add sensitive-action approvals;
   - add continuous monitoring and evaluation.

---

## Phase-level target structure

```text
backend/app/
  api/
    chat.py
    analytics.py
  llm/
    local_llm.py
    prompt_manager.py
  agents/
    orchestrator.py
    query_agent.py
    research_agent.py
    rag_agent.py
    sentiment_agent.py
    analytics_agent.py
  mcp/
    mcp_client.py
    server_registry.py
  services/
    web_search.py
    sentiment_service.py
    document_service.py
    analytics_service.py
  rag/
    embeddings.py
    retriever.py
    vector_store.py

mcp_servers/
  research_server.py
  database_server.py
  document_server.py
  analytics_server.py

models/
  sentiment_model/
```

## Immediate next sprint

- [x] Make intent routing structured and testable.
- [ ] Add an agent/tool trace in the chat response metadata.
- [ ] Add MCP/source/tool status in the Electron sidebar.
- [ ] Add an evidence-first sentiment response format.
- [ ] Add `insufficient_data` UI handling.
- [ ] Add tests for:
  - [ ] stock-price prompt routing;
  - [ ] specific news-sentiment prompt routing;
  - [ ] vague prompt handling;
  - [ ] zero-result and upstream API failure cases;
  - [ ] MCP timeout and unavailable-server cases.
  - [ ] unsupported or unsafe tool arguments.

## Critical decision to make before implementation

- [ ] Select the first production search provider.
- [ ] Select the first vector store:
  - [ ] FAISS (recommended for local MVP);
  - [ ] PGVector; or
  - [ ] Redis.
- [ ] Select LangGraph versus a custom stateful orchestrator.
- [ ] Select the first customer-feedback source.
- [ ] Select the sentiment model and supported languages.
- [ ] Decide which external actions, if any, are allowed in the MVP.
