"""Pydantic request / response DTOs used by the HTTP API and tool layer."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Body of POST /api/chat."""

    user_id: str = Field(min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """Non-streaming chat response (used mainly for documentation)."""

    conversation_id: str
    answer: str


class MessageOut(BaseModel):
    """Serialised message returned by conversation endpoints."""

    id: str
    role: str
    content: str
    created_at: datetime


class ConversationOut(BaseModel):
    """Full conversation snapshot including optional summary."""

    id: str
    user_id: str
    messages: list[MessageOut]
    summary: str | None = None


class MemoryOut(BaseModel):
    """Single persistent memory fact returned by the memory API."""

    id: str
    user_id: str
    fact: str
    evidence: str
    source_message_id: str
    created_at: datetime


class ToolError(BaseModel):
    """Structured error payload returned by every tool failure."""

    code: str
    message: str
    retryable: bool = False
    details: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """Uniform envelope for successful and failed tool executions."""

    ok: bool
    data: Any = None
    error: ToolError | None = None


class TokenAllocation(BaseModel):
    """Token-budget snapshot emitted on every LLM iteration."""

    system: int = 0
    tools: int = 0
    persistent_memory: int = 0
    summary_memory: int = 0
    recent_turns: int = 0
    retrieved_documents: int = 0
    tool_results: int = 0
    current_query: int = 0
    input_budget: int
    reserved_output: int
    total_input: int


class TraceOut(BaseModel):
    """Collection of tool-trace records for a conversation."""

    conversation_id: str
    iterations: list[dict[str, Any]]
