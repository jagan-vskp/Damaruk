from __future__ import annotations

import json
import tkinter as tk
from tkinter import ttk

from .core import AgentEngine


class DamarukDesktopApp:
    def __init__(self):
        self.engine = AgentEngine(tool_approval=lambda _name, _args: True)
        self.engine.mcp.register_data_source(
            "local_notes",
            lambda query: {"source": "local_notes", "query": query, "result": f"No local notes matched '{query}'."},
        )
        self.engine.mcp.register_tool("echo", lambda message: {"echo": message})

        self.root = tk.Tk()
        self.root.title("Damaruk - Agentic AI Desktop")
        self.root.geometry("900x600")

        frame = ttk.Frame(self.root, padding=10)
        frame.pack(fill=tk.BOTH, expand=True)

        self.query = tk.StringVar()
        ttk.Label(frame, text="Prompt").pack(anchor=tk.W)
        ttk.Entry(frame, textvariable=self.query).pack(fill=tk.X)

        button_row = ttk.Frame(frame)
        button_row.pack(fill=tk.X, pady=8)
        ttk.Button(button_row, text="Ask Local LLM", command=self.ask_llm).pack(side=tk.LEFT, padx=4)
        ttk.Button(button_row, text="Research Web", command=self.research).pack(side=tk.LEFT, padx=4)
        ttk.Button(button_row, text="Retrieve Sources", command=self.retrieve_sources).pack(side=tk.LEFT, padx=4)
        ttk.Button(button_row, text="Sentiment", command=self.sentiment).pack(side=tk.LEFT, padx=4)
        ttk.Button(button_row, text="Synthesize", command=self.synthesize).pack(side=tk.LEFT, padx=4)
        ttk.Button(button_row, text="Run Tool", command=self.run_tool).pack(side=tk.LEFT, padx=4)

        self.output = tk.Text(frame, wrap=tk.WORD, height=28)
        self.output.pack(fill=tk.BOTH, expand=True)

        self.print_output(
            "Damaruk ready. MCP-enabled registries allow adding tools and data sources without changing this UI."
        )

    def print_output(self, value):
        if not isinstance(value, str):
            value = json.dumps(value, indent=2)
        self.output.insert(tk.END, value + "\n\n")
        self.output.see(tk.END)

    def ask_llm(self):
        self.print_output(self.engine.answer_question(self.query.get()))

    def research(self):
        self.print_output(self.engine.research_current_info(self.query.get()))

    def retrieve_sources(self):
        self.print_output(self.engine.retrieve_from_sources(self.query.get()))

    def sentiment(self):
        self.print_output(self.engine.analyze_sentiment(self.query.get()))

    def synthesize(self):
        findings = self.engine.retrieve_from_sources(self.query.get())
        findings.append(self.engine.research_current_info(self.query.get()))
        self.print_output(self.engine.synthesize_findings(findings))

    def run_tool(self):
        self.print_output(self.engine.execute_tool("echo", message=self.query.get()))

    def run(self):
        self.root.mainloop()
