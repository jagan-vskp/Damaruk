# Damaruk

Damaruk is an **agentic AI desktop application** that can:

1. answer questions with a local LLM;
2. research current information from the internet;
3. retrieve information from multiple data sources;
4. perform sentiment analysis on customer feedback, emails, documents, and news;
5. analyze findings, compare evidence, and provide meaningful conclusions;
6. execute approved actions through tools and APIs;
7. use MCP-style registration so new tools and data sources can be added without changing the core UI.

## Project Structure

- `/home/runner/work/Damaruk/Damaruk/damaruk/core.py` – core services and orchestration:
  - `LocalLLMClient`
  - `WebResearcher`
  - `SentimentAnalyzer`
  - `EvidenceAnalyzer`
  - `ToolExecutor`
  - `MCPRegistry`
  - `AgentEngine`
- `/home/runner/work/Damaruk/Damaruk/damaruk/ui.py` – Tkinter desktop UI
- `/home/runner/work/Damaruk/Damaruk/main.py` – app entry point
- `/home/runner/work/Damaruk/Damaruk/tests/test_core.py` – focused unit tests

## Run

```bash
cd /home/runner/work/Damaruk/Damaruk
python main.py
```

Optional local LLM environment variables:

- `DAMARUK_LLM_ENDPOINT` (default: `http://127.0.0.1:11434/v1/chat/completions`)
- `DAMARUK_LLM_MODEL` (default: `llama3`)

## Test

```bash
cd /home/runner/work/Damaruk/Damaruk
python -m unittest discover -s tests -p "test_*.py"
```
