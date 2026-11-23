"""Unit tests for ToolRegistry validation and the explicit-memory security gate."""

import pytest
from src.tools.registry import ToolRegistry
from src.integrations.knowledge import DemoKnowledgeAdapter
from src.models.tables import Message


@pytest.mark.asyncio
async def test_invalid_arguments_return_structured_error(db):
    """Out-of-range argument values produce an INVALID_ARGUMENTS ToolResult."""
    registry = ToolRegistry(db, "u1", DemoKnowledgeAdapter(), [])
    result = await registry.execute(
        "searchDocuments", '{"query":"x","limit":999}'
    )
    assert result["ok"] is False
    assert result["error"]["code"] == "INVALID_ARGUMENTS"


@pytest.mark.asyncio
async def test_memory_requires_exact_user_evidence(db):
    """rememberExplicitFact accepts only verbatim user quotes as evidence.

    A paraphrased fact is rejected; an exact quote from a user message is
    accepted and stored.
    """
    msg = Message(
        id="m1",
        conversation_id="c1",
        role="user",
        content="I prefer concise technical answers.",
    )
    registry = ToolRegistry(db, "u1", DemoKnowledgeAdapter(), [msg])
    rejected = await registry.execute(
        "rememberExplicitFact",
        '{"fact":"User likes concise answers","evidence":"User likes concise answers"}',
    )
    assert rejected["ok"] is False
    accepted = await registry.execute(
        "rememberExplicitFact",
        '{"fact":"I prefer concise technical answers.","evidence":"I prefer concise technical answers."}',
    )
    assert accepted["ok"] is True
