"""Read tool: search the document collection by free-text query."""
from __future__ import annotations

from .. import protocol as p
from ..knowledge_service import KnowledgeService
from .base import Tool


class DocumentSearchTool(Tool):
    name = "document_search"
    version = "1.0.0"
    description = (
        "Search the knowledge base and return matching documents. "
        "Use this when you need to find policy or help articles by topic."
    )
    required_scope = "search"
    cost_weight = 1

    def __init__(self, svc: KnowledgeService):
        self.svc = svc

    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Words to search for, e.g. 'refund policy'.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Max results to return (1-10).",
                    "minimum": 1,
                    "maximum": 10,
                    "default": 5,
                },
            },
            "required": ["query"],
        }

    def validate(self, args: dict) -> None:
        query = args.get("query")
        if not isinstance(query, str) or not query.strip():
            raise p.McpError(p.INVALID_PARAMS, "'query' is required and must be a non-empty string")
        limit = args.get("limit")
        if limit is not None and not (1 <= limit <= 10):
            raise p.McpError(p.INVALID_PARAMS, "'limit' must be between 1 and 10")

    def handle(self, args: dict) -> dict:
        query = args["query"]
        limit = args.get("limit", 5)
        hits = self.svc.search(query, limit)
        return {
            "content": [
                {"type": "text", "text": f'Found {len(hits)} document(s) for "{query}".'}
            ],
            "results": [
                {"id": d.id, "title": d.title, "category": d.category} for d in hits
            ],
        }
