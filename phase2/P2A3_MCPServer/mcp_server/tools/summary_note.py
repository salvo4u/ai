"""Write tool: save a summary note. Requires the 'write' scope."""
from __future__ import annotations

from .. import protocol as p
from ..knowledge_service import KnowledgeService
from .base import Tool


class SummaryNoteTool(Tool):
    name = "create_summary_note"
    version = "1.0.0"
    description = "Save a short summary note to the knowledge base and return its id."
    required_scope = "write"
    cost_weight = 5

    def __init__(self, svc: KnowledgeService):
        self.svc = svc

    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Note title."},
                "content": {"type": "string", "description": "Note body text."},
            },
            "required": ["title", "content"],
        }

    def validate(self, args: dict) -> None:
        if not isinstance(args.get("title"), str) or not args["title"].strip():
            raise p.McpError(p.INVALID_PARAMS, "'title' is required")
        if not isinstance(args.get("content"), str) or not args["content"].strip():
            raise p.McpError(p.INVALID_PARAMS, "'content' is required")

    def handle(self, args: dict) -> dict:
        note_id = self.svc.save_note(args["title"], args["content"])
        return {
            "content": [{"type": "text", "text": f"Saved note {note_id}."}],
            "noteId": note_id,
        }
