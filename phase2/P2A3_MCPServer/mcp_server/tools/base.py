"""The Tool contract.

A Tool is a model-invoked action. Everything a remote model needs to use it
lives here: a name, a description, and a JSON schema for the arguments. Write
these as if the caller has never seen your code -- because they haven't.
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class Tool(ABC):
    #: Unique name the client calls, e.g. "document_search".
    name: str = ""
    #: Schema version; bump on a breaking input change (see versioning-strategy).
    version: str = "1.0.0"
    #: One or two sentences: what it does and when to use it.
    description: str = ""
    #: Scope a caller must hold to invoke this tool, e.g. "search" or "write".
    required_scope: str = ""
    #: Rate-limit cost. Reads are cheap (1); writes cost more (5).
    cost_weight: int = 1

    @abstractmethod
    def input_schema(self) -> dict:
        """JSON Schema for the arguments object -- the real public contract."""

    @abstractmethod
    def validate(self, args: dict) -> None:
        """Reject bad input early by raising McpError(INVALID_PARAMS, ...)."""

    @abstractmethod
    def handle(self, args: dict) -> dict:
        """Do the work and return the result payload."""
