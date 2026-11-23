"""SQLAlchemy ORM table definitions.

All primary keys are UUID strings generated client-side. Timestamps are
timezone-aware UTC. JSON columns store free-form metadata and payloads.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, DateTime, Boolean, Integer, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.db import Base


def uid() -> str:
    """Generate a new UUID4 string for primary keys."""
    return str(uuid.uuid4())


def now() -> datetime:
    """Return the current UTC time (timezone-aware)."""
    return datetime.now(timezone.utc)


class Conversation(Base):
    """A single chat thread belonging to one user."""

    __tablename__ = "conversations"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )
    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at",
    )


class Message(Base):
    """One user or assistant turn inside a conversation."""

    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    conversation = relationship("Conversation", back_populates="messages")


class ConversationSummary(Base):
    """Rolling summary of older turns for a conversation.

    ``source_message_ids`` records which messages were folded into the
    current summary text, enabling auditability.
    """

    __tablename__ = "conversation_summaries"
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id"), primary_key=True
    )
    content: Mapped[str] = mapped_column(Text, default="")
    source_message_ids: Mapped[list] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now, onupdate=now
    )


class MemoryFact(Base):
    """User-scoped durable fact with verbatim evidence and provenance."""

    __tablename__ = "memory_facts"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String, index=True)
    fact: Mapped[str] = mapped_column(Text)
    evidence: Mapped[str] = mapped_column(Text)
    source_message_id: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class UserContext(Base):
    """Lightweight identity / permission profile for a user.

    Used by tool handlers to enforce document-read and cross-user isolation.
    Defaults to a least-privilege demo profile when no row exists.
    """

    __tablename__ = "user_context"
    user_id: Mapped[str] = mapped_column(String, primary_key=True)
    role: Mapped[str] = mapped_column(String, default="user")
    team: Mapped[str] = mapped_column(String, default="general")
    permissions: Mapped[list] = mapped_column(JSON, default=list)


class ToolTrace(Base):
    """Immutable audit record of every agent-loop step.

    ``kind`` is one of: llm_request, llm_response, tool_call, tool_result,
    final, iteration_cap.
    """

    __tablename__ = "tool_traces"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(String, index=True)
    iteration: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String)  # llm_request, tool_call, tool_result, final
    name: Mapped[str | None] = mapped_column(String, nullable=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SummaryNote(Base):
    """User-created free-form note (created via the createSummaryNote tool)."""

    __tablename__ = "summary_notes"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String, index=True)
    title: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class FollowUp(Base):
    """Scheduled follow-up reminder created by the scheduleFollowUp tool."""

    __tablename__ = "follow_ups"
    id: Mapped[str] = mapped_column(String, primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(String, index=True)
    topic: Mapped[str] = mapped_column(String)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
