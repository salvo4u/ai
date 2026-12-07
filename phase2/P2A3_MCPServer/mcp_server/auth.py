"""API-key authentication plus per-client scopes and a rate-limit tier.

An MCP server is a public interface: an unauthenticated caller must reach
nothing, and a caller authorized only for reads must not be able to write.
``authenticate`` enforces the first; ``require_scope`` the second.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import protocol as p


@dataclass(frozen=True)
class Client:
    id: str
    scopes: frozenset[str]
    tier: str

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


class AuthService:
    def __init__(self) -> None:
        self._keys: dict[str, Client] = {}

    def add_key(self, api_key: str, client: Client) -> None:
        self._keys[api_key] = client

    def authenticate(self, api_key: str | None) -> Client:
        client = self._keys.get(api_key) if api_key else None
        if client is None:
            raise p.McpError(p.UNAUTHENTICATED, "missing or invalid API key")
        return client

    def require_scope(self, client: Client, scope: str) -> None:
        if not client.has_scope(scope):
            raise p.McpError(
                p.FORBIDDEN,
                f"client '{client.id}' lacks required scope: {scope}",
            )
