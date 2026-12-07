"""Resources: client-readable context addressed by a URI.

Unlike a tool, the model does not invoke a resource to cause an action -- the
client reads it to load context. Rule of thumb: if it *does* something it is a
tool; if it *is* something you read, it is a resource.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .knowledge_service import KnowledgeService


@dataclass
class Resource:
    uri: str
    name: str
    description: str
    mime_type: str
    read: Callable[[], dict]


def document_collection(svc: KnowledgeService) -> Resource:
    return Resource(
        uri="docs://collection",
        name="Document collection",
        description="All documents in the knowledge base.",
        mime_type="application/json",
        read=lambda: {
            "documents": [
                {"id": d.id, "title": d.title, "category": d.category} for d in svc.all()
            ]
        },
    )


def usage_stats(svc: KnowledgeService) -> Resource:
    return Resource(
        uri="stats://usage",
        name="Usage statistics",
        description="Counts of documents, notes and searches.",
        mime_type="application/json",
        read=lambda: {
            "documents": svc.document_count,
            "notes": svc.note_count,
            "searches": svc.search_count,
        },
    )
