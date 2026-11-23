"""Persistence operations for user-scoped memory facts and context."""

from sqlalchemy.orm import Session
from sqlalchemy import select
from src.models.tables import MemoryFact, UserContext


class MemoryRepository:
    """Data-access object for durable user memory and identity context.

    Parameters
    ----------
    db:
        Active SQLAlchemy session.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_facts(self, user_id: str) -> list[MemoryFact]:
        """Return all persistent facts for ``user_id``, newest first."""
        return list(
            self.db.scalars(
                select(MemoryFact)
                .where(MemoryFact.user_id == user_id)
                .order_by(MemoryFact.created_at.desc())
            ).all()
        )

    def add_fact(
        self, user_id: str, fact: str, evidence: str, source_message_id: str
    ) -> MemoryFact:
        """Insert a new fact, or return the existing row if the text already exists.

        Exact evidence is stored for auditability; duplicate facts are not inserted.
        """
        existing = self.db.scalars(
            select(MemoryFact).where(
                MemoryFact.user_id == user_id, MemoryFact.fact == fact
            )
        ).first()
        if existing:
            return existing
        obj = MemoryFact(
            user_id=user_id,
            fact=fact,
            evidence=evidence,
            source_message_id=source_message_id,
        )
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def delete_fact(self, user_id: str, fact_id: str) -> bool:
        """Delete a fact only if it belongs to ``user_id``. Returns success flag."""
        obj = self.db.get(MemoryFact, fact_id)
        if not obj or obj.user_id != user_id:
            return False
        self.db.delete(obj)
        self.db.commit()
        return True

    def get_user_context(self, user_id: str) -> dict:
        """Return the user's role / team / permissions, or a least-privilege default."""
        obj = self.db.get(UserContext, user_id)
        if not obj:
            return {
                "user_id": user_id,
                "role": "user",
                "team": "general",
                "permissions": ["documents:read"],
            }
        return {
            "user_id": user_id,
            "role": obj.role,
            "team": obj.team,
            "permissions": obj.permissions,
        }
