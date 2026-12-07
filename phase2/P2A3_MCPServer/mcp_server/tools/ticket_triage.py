"""Classifies a support ticket into a category and priority (wraps Project 1)."""
from __future__ import annotations

from .. import protocol as p
from ..knowledge_service import KnowledgeService
from .base import Tool


class TicketTriageTool(Tool):
    name = "ticket_triage"
    version = "1.0.0"
    description = (
        "Classify an incoming support ticket into a category (billing, account, "
        "general) and priority (low, medium, high)."
    )
    required_scope = "triage"
    cost_weight = 5

    def __init__(self, svc: KnowledgeService):
        self.svc = svc

    def input_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "The ticket subject line."},
                "body": {"type": "string", "description": "The full text of the customer's message."},
            },
            "required": ["subject", "body"],
        }

    def validate(self, args: dict) -> None:
        if not isinstance(args.get("subject"), str) or not args["subject"].strip():
            raise p.McpError(p.INVALID_PARAMS, "'subject' is required")
        if not isinstance(args.get("body"), str) or not args["body"].strip():
            raise p.McpError(p.INVALID_PARAMS, "'body' is required")

    def handle(self, args: dict) -> dict:
        r = self.svc.triage(args["subject"], args["body"])
        return {
            "content": [
                {"type": "text", "text": f"Triaged as {r['category']} / {r['priority']}."}
            ],
            "category": r["category"],
            "priority": r["priority"],
        }
