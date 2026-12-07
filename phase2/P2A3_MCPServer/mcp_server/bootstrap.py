"""Builds a fully-wired McpServer. Shared by the FastAPI app, the stdio server,
and the in-process demo so they all expose the same capabilities and keys.
"""
from __future__ import annotations

from .auth import AuthService, Client
from .dispatcher import McpServer
from .knowledge_service import KnowledgeService
from .prompts import summarize_documents, triage_ticket
from .rate_limiter import RateLimiter
from .resources import document_collection, usage_stats
from .telemetry import AuditLog, Metrics
from .tools.document_search import DocumentSearchTool
from .tools.summary_note import SummaryNoteTool
from .tools.ticket_triage import TicketTriageTool

# Demo API keys -> clients. In production these would be issued/managed securely.
DEMO_KEYS = {
    "key-analyst": Client("analyst", frozenset({"search", "triage", "write", "read"}), "pro"),
    "key-reader": Client("reader", frozenset({"search", "read"}), "free"),
    "key-freebie": Client("freebie", frozenset({"search", "triage", "write", "read"}), "free"),
}


def build_server(name: str = "knowledge-server", svc: KnowledgeService | None = None) -> McpServer:
    svc = svc or KnowledgeService()
    auth = AuthService()
    for key, client in DEMO_KEYS.items():
        auth.add_key(key, client)

    return (
        McpServer(name, auth, RateLimiter(), AuditLog(), Metrics())
        .add_tool(DocumentSearchTool(svc))
        .add_tool(TicketTriageTool(svc))
        .add_tool(SummaryNoteTool(svc))
        .add_resource(document_collection(svc))
        .add_resource(usage_stats(svc))
        .add_prompt(triage_ticket())
        .add_prompt(summarize_documents())
    )
