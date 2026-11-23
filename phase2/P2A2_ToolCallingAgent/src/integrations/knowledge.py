"""Knowledge-base adapter contract and demo implementation.

The KnowledgeAdapter protocol is the only surface the agent tools use to
talk to document storage / semantic search / RAG. Replace DemoKnowledgeAdapter
with a production adapter that delegates to Phase 1 components.
"""

from typing import Protocol


class KnowledgeAdapter(Protocol):
    """Protocol that any Phase 1 knowledge integration must satisfy."""

    async def search_documents(self, query: str, filters: dict, limit: int) -> list[dict]:
        """Semantic / keyword search returning a list of document dicts."""
        ...

    async def get_document(self, doc_id: str) -> dict | None:
        """Fetch a single document by ID, or None if not found."""
        ...

    async def rag_query(self, query: str, source_ids: list[str] | None) -> dict:
        """Run the Phase 1 RAG pipeline and return sources / answer payload."""
        ...

    async def list_recent_documents(self, limit: int, since: str | None) -> list[dict]:
        """List recently updated documents, optionally filtered by timestamp."""
        ...


class DemoKnowledgeAdapter:
    """Replace this adapter with wrappers around Phase 1 vector search/document store.

    Contains two static demo records so the agent can be exercised without
    a real knowledge base. All methods are async to match the production
    contract.
    """

    def __init__(self) -> None:
        self.docs = [
            {
                "id": "demo-architecture",
                "title": "Demo architecture",
                "content": (
                    "The demo knowledge adapter is a placeholder. "
                    "Connect P1A2 semantic search and P1A3 RAG here."
                ),
                "updated_at": "2026-01-01",
            },
            {
                "id": "demo-deployment",
                "title": "Deployment notes",
                "content": (
                    "No production documents are loaded. "
                    "Replace DemoKnowledgeAdapter with your Phase 1 repositories."
                ),
                "updated_at": "2026-01-02",
            },
        ]

    async def search_documents(self, query: str, filters: dict, limit: int) -> list[dict]:
        """Naive keyword intersection search over the two demo documents."""
        words = set(query.lower().split())
        results = [
            d
            for d in self.docs
            if words.intersection((d["title"] + " " + d["content"]).lower().split())
        ]
        return results[:limit]

    async def get_document(self, doc_id: str) -> dict | None:
        """Return the demo document with the given ID, or None."""
        return next((d for d in self.docs if d["id"] == doc_id), None)

    async def rag_query(self, query: str, source_ids: list[str] | None) -> dict:
        """Return source material only; does not invent an answer."""
        docs = [d for d in self.docs if not source_ids or d["id"] in source_ids]
        return {
            "configured": False,
            "message": (
                "Demo adapter only returns source material; "
                "connect the Phase 1 RAG chatbot here."
            ),
            "query": query,
            "sources": docs[:5],
        }

    async def list_recent_documents(self, limit: int, since: str | None) -> list[dict]:
        """Return the first ``limit`` demo documents (no real recency filter)."""
        return self.docs[:limit]
