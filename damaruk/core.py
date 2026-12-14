from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Optional


class LocalLLMClient:
    """Client for an OpenAI-compatible local LLM endpoint."""

    def __init__(self, endpoint: Optional[str] = None, model: Optional[str] = None):
        self.endpoint = endpoint or os.getenv("DAMARUK_LLM_ENDPOINT", "http://127.0.0.1:11434/v1/chat/completions")
        self.model = model or os.getenv("DAMARUK_LLM_MODEL", "llama3")

    def answer(self, question: str) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": question}],
            "temperature": 0.2,
        }
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()
        except Exception as exc:  # noqa: BLE001
            return f"Local LLM unavailable ({exc}). Configure DAMARUK_LLM_ENDPOINT and run a local model."


class WebResearcher:
    """Fetches current information from the public web."""

    API = "https://api.duckduckgo.com/?format=json&no_html=1&skip_disambig=1&q="

    def research(self, query: str) -> Dict[str, Any]:
        url = f"{self.API}{urllib.parse.quote(query)}"
        try:
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
            snippets: List[str] = []
            if data.get("AbstractText"):
                snippets.append(data["AbstractText"])
            for topic in data.get("RelatedTopics", []):
                if isinstance(topic, dict) and topic.get("Text"):
                    snippets.append(topic["Text"])
                if len(snippets) >= 3:
                    break
            return {
                "query": query,
                "source": "duckduckgo",
                "snippets": snippets,
                "source_url": data.get("AbstractURL", ""),
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "query": query,
                "source": "duckduckgo",
                "snippets": [f"Research unavailable: {exc}"],
                "source_url": "",
            }


class SentimentAnalyzer:
    POSITIVE = {"good", "great", "excellent", "love", "happy", "improved", "fast", "helpful"}
    NEGATIVE = {"bad", "poor", "terrible", "hate", "slow", "issue", "problem", "angry", "delay"}

    def analyze(self, text: str) -> Dict[str, Any]:
        words = [w.strip(".,!?;:\"'()[]{}<>\n\t").lower() for w in text.split()]
        pos = sum(1 for word in words if word in self.POSITIVE)
        neg = sum(1 for word in words if word in self.NEGATIVE)
        score = pos - neg
        if score > 0:
            label = "positive"
        elif score < 0:
            label = "negative"
        else:
            label = "neutral"
        return {"label": label, "score": score, "positive_hits": pos, "negative_hits": neg}


class EvidenceAnalyzer:
    def analyze(self, findings: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
        findings_list = list(findings)
        sources = [item.get("source", "unknown") for item in findings_list]
        sentiments = [item.get("sentiment", {}).get("label", "unknown") for item in findings_list]
        source_counts = Counter(sources)
        sentiment_counts = Counter(sentiments)
        dominant_sentiment = sentiment_counts.most_common(1)[0][0] if sentiment_counts else "unknown"
        conclusion = (
            f"Most evidence comes from {source_counts.most_common(1)[0][0]} "
            f"with predominantly {dominant_sentiment} sentiment."
            if source_counts
            else "No evidence available."
        )
        return {
            "source_distribution": dict(source_counts),
            "sentiment_distribution": dict(sentiment_counts),
            "conclusion": conclusion,
        }


class ToolExecutor:
    def __init__(self, approval_callback: Optional[Callable[[str, Dict[str, Any]], bool]] = None):
        self._tools: Dict[str, Callable[..., Any]] = {}
        self._approval = approval_callback or (lambda _name, _args: False)

    def register_tool(self, name: str, func: Callable[..., Any]) -> None:
        self._tools[name] = func

    def execute(self, name: str, **kwargs: Any) -> Any:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        if not self._approval(name, kwargs):
            return {"status": "blocked", "reason": "Tool execution not approved."}
        return {"status": "ok", "result": self._tools[name](**kwargs)}

    def list_tools(self) -> List[str]:
        return sorted(self._tools.keys())


@dataclass
class DataSource:
    name: str
    fetch: Callable[[str], Dict[str, Any]]


class MCPRegistry:
    """MCP-style dynamic registry for tools and data sources."""

    def __init__(self, tool_executor: ToolExecutor):
        self.tool_executor = tool_executor
        self.data_sources: Dict[str, DataSource] = {}

    def register_tool(self, name: str, func: Callable[..., Any]) -> None:
        self.tool_executor.register_tool(name, func)

    def register_data_source(self, name: str, fetch: Callable[[str], Dict[str, Any]]) -> None:
        self.data_sources[name] = DataSource(name=name, fetch=fetch)

    def ingest_manifest(self, manifest: Dict[str, Any]) -> None:
        for source in manifest.get("data_sources", []):
            name = source["name"]
            kind = source.get("kind", "static")
            if kind == "static":
                payload = source.get("payload", "")
                self.register_data_source(name, lambda query, p=payload: {"source": name, "query": query, "result": p})


class AgentEngine:
    def __init__(self, tool_approval: Optional[Callable[[str, Dict[str, Any]], bool]] = None):
        self.llm = LocalLLMClient()
        self.web = WebResearcher()
        self.sentiment = SentimentAnalyzer()
        self.tools = ToolExecutor(approval_callback=tool_approval)
        self.mcp = MCPRegistry(self.tools)
        self.evidence = EvidenceAnalyzer()

    def answer_question(self, question: str) -> str:
        return self.llm.answer(question)

    def research_current_info(self, query: str) -> Dict[str, Any]:
        return self.web.research(query)

    def retrieve_from_sources(self, query: str) -> List[Dict[str, Any]]:
        results = []
        for source in self.mcp.data_sources.values():
            results.append(source.fetch(query))
        return results

    def analyze_sentiment(self, text: str) -> Dict[str, Any]:
        return self.sentiment.analyze(text)

    def synthesize_findings(self, findings: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
        enriched = []
        for finding in findings:
            text = json.dumps(finding)
            enriched.append({**finding, "sentiment": self.analyze_sentiment(text)})
        return self.evidence.analyze(enriched)

    def execute_tool(self, name: str, **kwargs: Any) -> Any:
        return self.tools.execute(name, **kwargs)
