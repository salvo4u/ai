"""JSON-RPC 2.0 envelope helpers plus MCP method names and error codes.

MCP rides on JSON-RPC 2.0. Client and server exchange messages using the method
names below. Error codes follow the JSON-RPC base codes plus a few MCP-specific
ones. Python's built-in ``json`` module does the parsing/writing.
"""
from __future__ import annotations

import json
from typing import Any

# The protocol version this server speaks (negotiated during initialize).
PROTOCOL_VERSION = "2025-06-18"

# ----- method names (the "verbs" of MCP) -----
INITIALIZE = "initialize"
TOOLS_LIST = "tools/list"
TOOLS_CALL = "tools/call"
RESOURCES_LIST = "resources/list"
RESOURCES_READ = "resources/read"
PROMPTS_LIST = "prompts/list"
PROMPTS_GET = "prompts/get"

# ----- JSON-RPC standard error codes -----
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

# ----- application / MCP-specific error codes -----
UNAUTHENTICATED = -32001  # missing / bad credentials
FORBIDDEN = -32002        # authenticated but missing scope
RATE_LIMITED = -32003     # too many calls
UPSTREAM_DOWN = -32004    # backing service unavailable


class McpError(Exception):
    """A failure we turn into a structured JSON-RPC error, never a stack trace."""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def parse_request(raw: str) -> tuple[Any, str, dict]:
    """Parse a raw request into (id, method, params)."""
    obj = json.loads(raw)
    params = obj.get("params")
    if not isinstance(params, dict):
        params = {}
    return obj.get("id"), obj.get("method"), params


def result(req_id: Any, payload: Any) -> str:
    """Build a success reply."""
    return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": payload})


def error(req_id: Any, code: int, message: str, data: Any = None) -> str:
    """Build a structured error reply (never a raw exception)."""
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return json.dumps({"jsonrpc": "2.0", "id": req_id, "error": err})


def request(req_id: Any, method: str, params: Any = None) -> str:
    """Build an outbound request (used by the client)."""
    return json.dumps(
        {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    )
