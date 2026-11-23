"""Persistence operations for conversations, messages, summaries and traces."""

from sqlalchemy.orm import Session
from sqlalchemy import select
from src.models.tables import Conversation, Message, ConversationSummary, ToolTrace


class ConversationRepository:
    """Data-access object for the conversation aggregate.

    Parameters
    ----------
    db:
        Active SQLAlchemy session. All mutations are committed immediately.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, user_id: str) -> Conversation:
        """Create and persist a new empty conversation for ``user_id``."""
        obj = Conversation(user_id=user_id)
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def get(self, conversation_id: str) -> Conversation | None:
        """Return the conversation row or None if it does not exist."""
        return self.db.get(Conversation, conversation_id)

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: dict | None = None,
    ) -> Message:
        """Append a message to the conversation and return the new row."""
        obj = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            metadata_json=metadata or {},
        )
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def messages(self, conversation_id: str) -> list[Message]:
        """Return all messages for the conversation in chronological order."""
        return list(
            self.db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at)
            ).all()
        )

    def get_summary(self, conversation_id: str) -> ConversationSummary | None:
        """Return the rolling summary row, or None if none has been written."""
        return self.db.get(ConversationSummary, conversation_id)

    def save_summary(
        self, conversation_id: str, content: str, source_ids: list[str]
    ) -> ConversationSummary:
        """Create or update the rolling summary and its provenance list."""
        obj = self.get_summary(conversation_id)
        if obj is None:
            obj = ConversationSummary(conversation_id=conversation_id)
            self.db.add(obj)
        obj.content = content
        obj.source_message_ids = source_ids
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def trace(self, conversation_id: str) -> list[ToolTrace]:
        """Return every tool-trace record for the conversation, oldest first."""
        return list(
            self.db.scalars(
                select(ToolTrace)
                .where(ToolTrace.conversation_id == conversation_id)
                .order_by(ToolTrace.created_at)
            ).all()
        )

    def add_trace(
        self,
        conversation_id: str,
        iteration: int,
        kind: str,
        name: str | None,
        payload: dict,
    ) -> ToolTrace:
        """Persist a single observability event for the agent loop."""
        obj = ToolTrace(
            conversation_id=conversation_id,
            iteration=iteration,
            kind=kind,
            name=name,
            payload=payload,
        )
        self.db.add(obj)
        self.db.commit()
        return obj
