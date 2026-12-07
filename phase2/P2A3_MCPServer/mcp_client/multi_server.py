"""Connects to several MCP servers at once and presents one merged tool list.

When two servers expose a tool with the same name, both are kept and
disambiguated by prefixing the server name ("serverA.search" vs "serverB.search").
Unique names stay usable as-is.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .client import McpClient


@dataclass(frozen=True)
class Routed:
    exposed_name: str
    real_name: str
    client: McpClient
    server: str


class MultiServerRouter:
    def __init__(self) -> None:
        self._clients: list[McpClient] = []
        self._table: dict[str, Routed] = {}

    def add(self, client: McpClient) -> "MultiServerRouter":
        client.initialize()
        self._clients.append(client)
        return self

    def build_routing_table(self) -> "MultiServerRouter":
        self._table.clear()

        # First pass: which plain names collide across servers?
        counts: Counter[str] = Counter()
        for c in self._clients:
            for t in c.list_tools():
                counts[t["name"]] += 1
        collisions = {name for name, n in counts.items() if n > 1}

        # Second pass: namespace only the colliding names.
        for c in self._clients:
            for t in c.list_tools():
                real = t["name"]
                exposed = f"{c.server_name}.{real}" if real in collisions else real
                self._table[exposed] = Routed(exposed, real, c, c.server_name)
        return self

    def tool_names(self) -> list[str]:
        return list(self._table.keys())

    def has(self, exposed_name: str) -> bool:
        return exposed_name in self._table

    def resolve(self, logical_name: str) -> str | None:
        """Resolve a logical name to its exposed name: exact match, or a unique
        namespaced match. Returns None if absent or ambiguous."""
        if logical_name in self._table:
            return logical_name
        found = None
        for exposed in self._table:
            if exposed.endswith("." + logical_name):
                if found is not None:
                    return None  # ambiguous
                found = exposed
        return found

    def call(self, exposed_name: str, args: dict) -> dict:
        routed = self._table.get(exposed_name)
        if routed is None:
            raise ValueError(f"no such tool: {exposed_name}")
        return routed.client.call_tool(routed.real_name, args)
