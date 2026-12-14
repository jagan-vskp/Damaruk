import unittest

from damaruk.core import AgentEngine, EvidenceAnalyzer, SentimentAnalyzer, ToolExecutor


class SentimentAnalyzerTests(unittest.TestCase):
    def test_positive_sentiment(self):
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("great helpful improved")
        self.assertEqual(result["label"], "positive")

    def test_negative_sentiment(self):
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze("bad slow problem")
        self.assertEqual(result["label"], "negative")


class EvidenceAnalyzerTests(unittest.TestCase):
    def test_conclusion_uses_dominant_source_and_sentiment(self):
        analyzer = EvidenceAnalyzer()
        result = analyzer.analyze(
            [
                {"source": "web", "sentiment": {"label": "positive"}},
                {"source": "web", "sentiment": {"label": "positive"}},
                {"source": "crm", "sentiment": {"label": "negative"}},
            ]
        )
        self.assertIn("web", result["conclusion"])
        self.assertIn("positive", result["conclusion"])


class ToolExecutorTests(unittest.TestCase):
    def test_blocks_unapproved_tool(self):
        tools = ToolExecutor(approval_callback=lambda _name, _args: False)
        tools.register_tool("x", lambda: "ok")
        result = tools.execute("x")
        self.assertEqual(result["status"], "blocked")

    def test_executes_approved_tool(self):
        tools = ToolExecutor(approval_callback=lambda _name, _args: True)
        tools.register_tool("x", lambda: "ok")
        result = tools.execute("x")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["result"], "ok")


class MCPRegistryTests(unittest.TestCase):
    def test_new_data_source_available_without_ui_change(self):
        engine = AgentEngine(tool_approval=lambda _name, _args: True)
        engine.mcp.ingest_manifest(
            {
                "data_sources": [
                    {"name": "customer_feedback", "kind": "static", "payload": "satisfaction score up"}
                ]
            }
        )
        results = engine.retrieve_from_sources("q4")
        self.assertTrue(any(item["source"] == "customer_feedback" for item in results))


if __name__ == "__main__":
    unittest.main()
