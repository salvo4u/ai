"""Stands in for Project 1 (triage) and Project 2 (knowledge agent).

A tiny in-memory store so the MCP layer has something real to expose. The
``up`` switch lets us demonstrate graceful degradation when the backend is down.
"""
from __future__ import annotations

from dataclasses import dataclass


class ServiceUnavailable(RuntimeError):
    """Raised when the backend is 'down'. The dispatcher maps this to UPSTREAM_DOWN."""


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    category: str
    body: str


class KnowledgeService:
    def __init__(self) -> None:
        self._docs: dict[str, Doc] = {}
        self._notes: list[dict] = []
        self._searches = 0
        self._up = True
        for d in [
            Doc("DOC-1", "Refund Policy", "billing",
                "Customers may request a refund within 30 days of purchase."),
            Doc("DOC-2", "Password Reset", "account",
                "Reset a password from the login page using the forgot-password link."),
            Doc("DOC-3", "Data Export", "account",
                "Account data can be exported as CSV from settings once per day."),
            Doc("DOC-4", "Billing Cycles", "billing",
                "Invoices are generated on the first of each month for the prior period."),
        ]:
            self._docs[d.id] = d

    # -- outage switch --
    def set_up(self, value: bool) -> None:
        self._up = value

    @property
    def is_up(self) -> bool:
        return self._up

    def _ensure_up(self) -> None:
        if not self._up:
            raise ServiceUnavailable("knowledge backend is down")

    # -- capabilities --
    def search(self, query: str, limit: int = 5) -> list[Doc]:
        self._ensure_up()
        self._searches += 1
        q = query.lower()
        hits: list[Doc] = []
        for d in self._docs.values():
            if q in d.title.lower() or q in d.body.lower():
                hits.append(d)
                if len(hits) >= limit:
                    break
        return hits

    def get(self, doc_id: str) -> Doc | None:
        self._ensure_up()
        return self._docs.get(doc_id)

    def all(self) -> list[Doc]:
        self._ensure_up()
        return list(self._docs.values())

    def triage(self, subject: str, body: str) -> dict:
        """Small keyword classifier standing in for Project 1's triage model."""
        self._ensure_up()
        t = f"{subject} {body}".lower()
        if any(w in t for w in ("refund", "invoice", "charge")):
            category = "billing"
        elif any(w in t for w in ("password", "login", "export")):
            category = "account"
        else:
            category = "general"
        if any(w in t for w in ("urgent", "immediately", "asap")):
            priority = "high"
        elif any(w in t for w in ("whenever", "no rush")):
            priority = "low"
        else:
            priority = "medium"
        return {"category": category, "priority": priority}

    def save_note(self, title: str, content: str) -> str:
        self._ensure_up()
        note_id = f"NOTE-{len(self._notes) + 1}"
        self._notes.append({"id": note_id, "title": title, "content": content})
        return note_id

    # -- stats --
    @property
    def document_count(self) -> int:
        return len(self._docs)

    @property
    def note_count(self) -> int:
        return len(self._notes)

    @property
    def search_count(self) -> int:
        return self._searches
