"""Shared pytest fixtures for the Phase 2 knowledge-assistant test suite.

Provides an in-memory SQLite session that is created and torn down around
each test that requests the ``db`` fixture.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.db import Base
from src.models import tables


@pytest.fixture
def db():
    """Yield a fresh in-memory SQLAlchemy session with all tables created.

    The schema is dropped after the test finishes so tests remain isolated.
    """
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)
