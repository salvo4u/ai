"""Database engine, session factory, and schema initialisation.

Uses SQLAlchemy 2.x declarative mapping. SQLite is the default for easy
local runs; any SQLAlchemy-compatible URL can be supplied via settings.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from src.config import settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    """Import all table models and create missing tables.

    Called once at application startup. Safe to call repeatedly.
    """
    from src.models.tables import (
        Conversation,
        Message,
        MemoryFact,
        ToolTrace,
        ConversationSummary,
        UserContext,
        SummaryNote,
        FollowUp,
    )
    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency that yields a request-scoped SQLAlchemy session.

    The session is always closed after the request finishes, even on error.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
