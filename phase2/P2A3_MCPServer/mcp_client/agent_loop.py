"""A stand-in for Project 2's LLM conversation loop.

A real loop would hand the discovered tool schemas to a model and let it decide
what to call. To keep this project focused on the MCP interface, we use a tiny
rule-based planner: it reads the user's goal, picks a discovered tool, and calls
it through the router. Nothing is hardcoded to a specific server -- it only uses
tools discovered at runtime.
"""
from __future__ import annotations

import re

from .multi_server import MultiServerRouter


class AgentLoop:
    def __init__(self, router: MultiServerRouter):
        self._router = router

    def handle(self, goal: str) -> str:
        g = goal.lower()

        triage = self._router.resolve("ticket_triage")
        if ("triage" in g or "ticket" in g) and triage:
            return _text(self._router.call(triage, {"subject": goal, "body": goal}))

        search = self._router.resolve("document_search")
        if any(w in g for w in ("search", "find", "policy")) and search:
            query = re.sub(r"(?i)search|find|policy|for|about", "", goal).strip()
            return _text(self._router.call(search, {"query": query or goal}))

        return f"No matching tool among: {self._router.tool_names()}"


def _text(result: dict) -> str:
    content = result.get("content")
    if isinstance(content, list) and content and isinstance(content[0], dict):
        return str(content[0].get("text"))
    return str(result)
