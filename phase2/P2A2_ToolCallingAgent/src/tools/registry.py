"""Tool registry: schemas, validation, dispatch and concrete handlers.

Every tool the agent may call is declared here with a Pydantic argument
model, a human-readable description, and an async handler. Execution is
bounded by a timeout and always returns a structured ToolResult envelope.
"""

import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Callable
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session
from src.integrations.knowledge import KnowledgeAdapter
from src.repositories.memory_repository import MemoryRepository
from src.models.tables import SummaryNote, FollowUp, Message
from src.models.schemas import ToolResult, ToolError
from src.config import settings


class ToolArgs(BaseModel):
    """Base class for all tool argument models (extra fields forbidden)."""

    model_config = ConfigDict(extra="forbid")


class SearchArgs(ToolArgs):
    """Arguments for the searchDocuments tool."""

    query: str = Field(min_length=2, max_length=1000)
    filters: dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=5, ge=1, le=20)


class DocumentArgs(ToolArgs):
    """Arguments for the getDocumentById tool."""

    doc_id: str = Field(min_length=1, max_length=256)


class RagArgs(ToolArgs):
    """Arguments for the ragQuery tool."""

    query: str = Field(min_length=2, max_length=2000)
    source_ids: list[str] | None = Field(default=None, max_length=20)


class RecentArgs(ToolArgs):
    """Arguments for the listRecentDocuments tool."""

    limit: int = Field(default=10, ge=1, le=50)
    since: str | None = None


class UserArgs(ToolArgs):
    """Arguments for the getUserContext tool."""

    user_id: str = Field(min_length=1, max_length=128)


class NoteArgs(ToolArgs):
    """Arguments for the createSummaryNote tool."""

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=10000)


class FollowUpArgs(ToolArgs):
    """Arguments for the scheduleFollowUp tool."""

    topic: str = Field(min_length=1, max_length=500)
    date: datetime


class RememberArgs(ToolArgs):
    """Arguments for the rememberExplicitFact tool.

    Both ``fact`` and ``evidence`` must be the exact same verbatim quote
    from a user message in the current conversation.
    """

    fact: str = Field(min_length=3, max_length=1000)
    evidence: str = Field(
        min_length=3,
        max_length=1000,
        description="Exact text explicitly stated by the user in this conversation",
    )


class ToolRegistry:
    """Validate, authorise and execute tool calls for a single user turn.

    Parameters
    ----------
    db:
        SQLAlchemy session used by handlers that write notes / follow-ups.
    user_id:
        Authenticated user; all side-effect tools are scoped to this identity.
    knowledge:
        KnowledgeAdapter providing document search / RAG capabilities.
    user_messages:
        Messages already present in the conversation (used by the
        rememberExplicitFact evidence check).
    """

    def __init__(
        self,
        db: Session,
        user_id: str,
        knowledge: KnowledgeAdapter,
        user_messages: list[Message],
    ) -> None:
        self.db = db
        self.user_id = user_id
        self.knowledge = knowledge
        self.user_messages = user_messages
        self.memory = MemoryRepository(db)
        self.specs: dict[str, tuple[type[BaseModel], Callable]] = {
            "searchDocuments": (SearchArgs, self.search_documents),
            "getDocumentById": (DocumentArgs, self.get_document),
            "ragQuery": (RagArgs, self.rag_query),
            "listRecentDocuments": (RecentArgs, self.list_recent),
            "getUserContext": (UserArgs, self.get_user_context),
            "createSummaryNote": (NoteArgs, self.create_note),
            "scheduleFollowUp": (FollowUpArgs, self.schedule_follow_up),
            "rememberExplicitFact": (RememberArgs, self.remember_explicit_fact),
        }

    def definitions(self) -> list[dict]:
        """Return OpenAI-compatible tool definitions for the current registry."""
        descriptions = {
            "searchDocuments": (
                "Search the knowledge base using semantic retrieval. "
                "Filters are adapter-specific."
            ),
            "getDocumentById": (
                "Retrieve the full content and metadata for a document ID."
            ),
            "ragQuery": (
                "Use the existing Phase 1 RAG pipeline to retrieve source material "
                "for a grounded answer."
            ),
            "listRecentDocuments": (
                "List recently updated documents using structured document-store querying."
            ),
            "getUserContext": (
                "Get the current user's role, team and permissions. "
                "Only the authenticated user's context is available."
            ),
            "createSummaryNote": "Persist a summary note for the current user.",
            "scheduleFollowUp": (
                "Schedule a follow-up for the current user using an ISO-8601 date/time."
            ),
            "rememberExplicitFact": (
                "Store a durable fact verbatim only when both fact and evidence "
                "are the exact same quote from a user message in this conversation."
            ),
        }
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": descriptions[name],
                    "parameters": model.model_json_schema(),
                },
            }
            for name, (model, _) in self.specs.items()
        ]

    async def execute(self, name: str, raw_arguments: str) -> dict:
        """Validate arguments, run the handler under a timeout, and return a ToolResult.

        All failure modes (unknown tool, validation, timeout, permission,
        unexpected exception) are converted into a structured error envelope
        so the agent never receives an unhandled exception.
        """
        if name not in self.specs:
            return ToolResult(
                ok=False,
                error=ToolError(code="UNKNOWN_TOOL", message=f"Unknown tool: {name}"),
            ).model_dump()
        model, handler = self.specs[name]
        try:
            args = model.model_validate_json(raw_arguments)
            result = await asyncio.wait_for(
                handler(args), timeout=settings.tool_timeout_seconds
            )
            return ToolResult(ok=True, data=result).model_dump(mode="json")
        except ValidationError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code="INVALID_ARGUMENTS",
                    message="Tool arguments failed validation",
                    details={"errors": exc.errors(include_url=False)},
                ),
            ).model_dump(mode="json")
        except asyncio.TimeoutError:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code="TIMEOUT",
                    message="Tool execution timed out",
                    retryable=True,
                ),
            ).model_dump(mode="json")
        except PermissionError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(code="FORBIDDEN", message=str(exc)),
            ).model_dump(mode="json")
        except Exception as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code="TOOL_EXECUTION_FAILED",
                    message=str(exc),
                    retryable=True,
                ),
            ).model_dump(mode="json")

    async def search_documents(self, a: SearchArgs) -> list[dict]:
        """Delegate to the knowledge adapter after checking documents:read permission."""
        context = self.memory.get_user_context(self.user_id)
        if "documents:read" not in context["permissions"]:
            raise PermissionError("User does not have documents:read permission")
        return await self.knowledge.search_documents(a.query, a.filters, a.limit)

    async def get_document(self, a: DocumentArgs) -> dict:
        """Fetch a single document; return a not-found marker when missing."""
        context = self.memory.get_user_context(self.user_id)
        if "documents:read" not in context["permissions"]:
            raise PermissionError("User does not have documents:read permission")
        doc = await self.knowledge.get_document(a.doc_id)
        return doc if doc else {"not_found": True, "doc_id": a.doc_id}

    async def rag_query(self, a: RagArgs) -> dict:
        """Run the Phase 1 RAG pipeline for the given query / source filter."""
        context = self.memory.get_user_context(self.user_id)
        if "documents:read" not in context["permissions"]:
            raise PermissionError("User does not have documents:read permission")
        return await self.knowledge.rag_query(a.query, a.source_ids)

    async def list_recent(self, a: RecentArgs) -> list[dict]:
        """List recently updated documents via the knowledge adapter."""
        context = self.memory.get_user_context(self.user_id)
        if "documents:read" not in context["permissions"]:
            raise PermissionError("User does not have documents:read permission")
        return await self.knowledge.list_recent_documents(a.limit, a.since)

    async def get_user_context(self, a: UserArgs) -> dict:
        """Return the calling user's own context; cross-user access is forbidden."""
        if a.user_id != self.user_id:
            raise PermissionError("Cannot access another user's context")
        return self.memory.get_user_context(self.user_id)

    async def create_note(self, a: NoteArgs) -> dict:
        """Persist a free-form summary note for the current user."""
        obj = SummaryNote(user_id=self.user_id, title=a.title, content=a.content)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return {
            "id": obj.id,
            "title": obj.title,
            "created_at": obj.created_at.isoformat(),
        }

    async def schedule_follow_up(self, a: FollowUpArgs) -> dict:
        """Schedule a future follow-up; date must be timezone-aware and in the future."""
        if a.date.tzinfo is None:
            raise ValueError("date must include a timezone")
        if a.date <= datetime.now(timezone.utc):
            raise ValueError("date must be in the future")
        obj = FollowUp(
            user_id=self.user_id, topic=a.topic, scheduled_for=a.date
        )
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return {
            "id": obj.id,
            "topic": obj.topic,
            "scheduled_for": obj.scheduled_for.isoformat(),
        }

    async def remember_explicit_fact(self, a: RememberArgs) -> dict:
        """Store a durable fact only when evidence is a verbatim user quote.

        Security boundary: evidence must occur verbatim in a user-authored
        message of the current conversation, and fact must equal evidence
        (no paraphrasing or inference allowed).
        """
        evidence = a.evidence.strip()
        if a.fact.strip() != evidence:
            raise PermissionError(
                "Persistent memory rejected: fact must be stored verbatim, "
                "not inferred or paraphrased"
            )
        source = next(
            (
                m
                for m in self.user_messages
                if m.role == "user" and evidence in m.content
            ),
            None,
        )
        if source is None:
            raise PermissionError(
                "Persistent memory rejected: evidence is not an exact quote "
                "from a user message"
            )
        fact = self.memory.add_fact(
            self.user_id, a.fact.strip(), evidence, source.id
        )
        return {
            "id": fact.id,
            "fact": fact.fact,
            "source_message_id": fact.source_message_id,
        }
