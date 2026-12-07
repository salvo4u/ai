"""A transport-agnostic MCP client. It never hardcodes the server's tools -- it
performs the initialize handshake and then asks the server what it exposes.
"""
from __future__ import annotations

import itertools
import json
from typing import Any

from mcp_server import protocol as p

from .transport import Transport


class McpClient:
    def __init__(self, transport: Transport):
        self._transport = transport
        self._ids = itertools.count(1)
        self.server_name = "server"

    # -- handshake + capability negotiation --
    def initialize(self) -> dict:
        result = self._rpc(
            p.INITIALIZE,
            {
                "protocolVersion": p.PROTOCOL_VERSION,
                "clientInfo": {"name": "demo-client", "version": "1.0.0"},
            },
        )
        info = result.get("serverInfo")
        if isinstance(info, dict) and info.get("name"):
            self.server_name = info["name"]
        return result

    # -- dynamic discovery --
    def list_tools(self) -> list[dict]:
        return self._rpc(p.TOOLS_LIST, {}).get("tools", [])

    def list_resources(self) -> list[dict]:
        return self._rpc(p.RESOURCES_LIST, {}).get("resources", [])

    def list_prompts(self) -> list[dict]:
        return self._rpc(p.PROMPTS_LIST, {}).get("prompts", [])

    # -- calls --
    def call_tool(self, name: str, arguments: dict) -> dict:
        return self._rpc(p.TOOLS_CALL, {"name": name, "arguments": arguments})

    def read_resource(self, uri: str) -> dict:
        return self._rpc(p.RESOURCES_READ, {"uri": uri})

    def get_prompt(self, name: str, arguments: dict) -> dict:
        return self._rpc(p.PROMPTS_GET, {"name": name, "arguments": arguments})

    # -- plumbing --
    def _rpc(self, method: str, params: Any) -> dict:
        req = p.request(next(self._ids), method, params)
        resp = json.loads(self._transport.send(req))
        if resp.get("error") is not None:
            err = resp["error"]
            raise p.McpError(int(err["code"]), str(err.get("message")), err.get("data"))
        result = resp.get("result")
        return result if isinstance(result, dict) else {}
