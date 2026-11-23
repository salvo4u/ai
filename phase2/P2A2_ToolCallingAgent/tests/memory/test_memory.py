"""Unit tests for user-scoped persistent memory isolation and deletion."""

from src.repositories.memory_repository import MemoryRepository


def test_memory_is_user_scoped_and_deletable(db):
    """Facts can only be deleted by their owning user; other users are rejected."""
    repo = MemoryRepository(db)
    fact = repo.add_fact(
        "u1", "Prefers concise answers", "I prefer concise answers", "msg-1"
    )
    assert len(repo.list_facts("u1")) == 1
    assert repo.delete_fact("u2", fact.id) is False
    assert repo.delete_fact("u1", fact.id) is True
