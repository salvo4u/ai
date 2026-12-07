"""The MCP server core. One entry point, ``dispatch``, takes a raw JSON-RPC
request plus the caller's API key and returns a raw JSON-RPC reply.

This class knows nothing about HTTP or stdio -- FastAPI and the stdio server both
wrap it. Order of defence on every call: authenticate -> route -> (for tool
calls) authorize scope -> rate limit -> validate args -> run -> record metrics
and audit. Any failure becomes a structured error, never a leaked exception.
"""
from __future__ import annotations

import json
import time
from typing import Any

from . import protocol as p
from .auth import AuthService, Client
from .knowledge_service import ServiceUnavailable
from .prompts import Prompt
from .rate_limiter import RateLimiter
from .resources import Resource
from .telemetry import AuditLog, Metrics
from .tools.base import Tool


class McpServer:
    def __init__(
        self,
        name: str,
        auth: AuthService,
        rate_limiter: RateLimiter,
        audit: AuditLog,
        metrics: Metrics,
    ) -> None:
        self.name = name
        self._auth = auth
        self._rate = rate_limiter
        self._audit = audit
        self._metrics = metrics
        self._tools: dict[str, Tool] = {}
        self._resources: dict[str, Resource] = {}
        self._prompts: dict[str, Prompt] = {}
        self._initialized_clients: set[str] = set()

    # -- registration (chainable) --
    def add_tool(self, tool: Tool) -> "McpServer":
        self._tools[tool.name] = tool
        return self

    def add_resource(self, resource: Resource) -> "McpServer":
        self._resources[resource.uri] = resource
        return self

    def add_prompt(self, prompt: Prompt) -> "McpServer":
        self._prompts[prompt.name] = prompt
        return self

    # -- health (what GET /health returns) --
    def health(self) -> dict:
        return {
            "status": "ok",
            "protocolVersion": p.PROTOCOL_VERSION,
            "capabilities": {
                "tools": len(self._tools),
                "resources": len(self._resources),
                "prompts": len(self._prompts),
            },
            "connectedClients": len(self._initialized_clients),
        }

    # -- the single request entry point --
    def dispatch(self, raw_json: str, api_key: str | None) -> str:
        req_id: Any = None
        try:
            req_id, method, params = p.parse_request(raw_json)
            client = self._auth.authenticate(api_key)  # unauthenticated -> nothing

            if method == p.INITIALIZE:
                return self._initialize(req_id, client)
            if method == p.TOOLS_LIST:
                return p.result(req_id, self._list_tools())
            if method == p.TOOLS_CALL:
                return self._call_tool(req_id, client, params)
            if method == p.RESOURCES_LIST:
                return p.result(req_id, self._list_resources())
            if method == p.RESOURCES_READ:
                return self._read_resource(req_id, client, params)
            if method == p.PROMPTS_LIST:
                return p.result(req_id, self._list_prompts())
            if method == p.PROMPTS_GET:
                return self._get_prompt(req_id, client, params)
            return p.error(req_id, p.METHOD_NOT_FOUND, f"unknown method: {method}")
        except p.McpError as e:
            return p.error(req_id, e.code, e.message, e.data)
        except Exception:
            # Never leak a stack trace to the caller.
            return p.error(req_id, p.INTERNAL_ERROR, "internal server error")

    # -- initialize / capability negotiation --
    def _initialize(self, req_id: Any, client: Client) -> str:
        self._initialized_clients.add(client.id)
        self._audit.record(client.id, p.INITIALIZE, self.name, "ok")
        return p.result(
            req_id,
            {
                "protocolVersion": p.PROTOCOL_VERSION,
                "serverInfo": {"name": self.name, "version": "1.0.0"},
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"listChanged": False},
                    "prompts": {"listChanged": False},
                },
            },
        )

    # -- tools --
    def _list_tools(self) -> dict:
        return {
            "tools": [
                {
                    "name": t.name,
                    "version": t.version,
                    "description": t.description,
                    "inputSchema": t.input_schema(),
                }
                for t in self._tools.values()
            ]
        }

    def _call_tool(self, req_id: Any, client: Client, params: dict) -> str:
        tool_name = params.get("name")
        args = params.get("arguments")
        if not isinstance(args, dict):
            args = {}

        tool = self._tools.get(tool_name)
        if tool is None:
            self._audit.record(client.id, p.TOOLS_CALL, str(tool_name), "not_found")
            return p.error(req_id, p.METHOD_NOT_FOUND, f"unknown tool: {tool_name}")

        start = time.perf_counter()
        error = False
        try:
            self._auth.require_scope(client, tool.required_scope)       # authorization
            self._rate.check(client.id, client.tier, tool.cost_weight)  # tiered rate limit
            tool.validate(args)                                         # never trust input
            try:
                payload = tool.handle(args)
            except ServiceUnavailable:
                # Graceful degradation: backend outage -> structured error, no crash.
                raise p.McpError(p.UPSTREAM_DOWN, "the underlying service is temporarily unavailable")
            self._audit.record(client.id, p.TOOLS_CALL, tool_name, "ok")
            return p.result(req_id, payload)
        except p.McpError as e:
            error = True
            self._audit.record(client.id, p.TOOLS_CALL, tool_name, f"error:{e.code}")
            return p.error(req_id, e.code, e.message, e.data)
        finally:
            self._metrics.record(tool_name, (time.perf_counter() - start) * 1000, error)

    # -- resources --
    def _list_resources(self) -> dict:
        return {
            "resources": [
                {
                    "uri": r.uri,
                    "name": r.name,
                    "description": r.description,
                    "mimeType": r.mime_type,
                }
                for r in self._resources.values()
            ]
        }

    def _read_resource(self, req_id: Any, client: Client, params: dict) -> str:
        uri = params.get("uri")
        self._auth.require_scope(client, "read")
        resource = self._resources.get(uri)
        if resource is None:
            self._audit.record(client.id, p.RESOURCES_READ, str(uri), "not_found")
            return p.error(req_id, p.INVALID_PARAMS, f"unknown resource: {uri}")
        self._audit.record(client.id, p.RESOURCES_READ, uri, "ok")
        return p.result(
            req_id,
            {
                "contents": [
                    {
                        "uri": resource.uri,
                        "mimeType": resource.mime_type,
                        "text": json.dumps(resource.read()),
                    }
                ]
            },
        )

    # -- prompts --
    def _list_prompts(self) -> dict:
        return {
            "prompts": [
                {
                    "name": pr.name,
                    "description": pr.description,
                    "arguments": [{"name": a, "required": True} for a in pr.arguments],
                }
                for pr in self._prompts.values()
            ]
        }

    def _get_prompt(self, req_id: Any, client: Client, params: dict) -> str:
        name = params.get("name")
        args = params.get("arguments")
        if not isinstance(args, dict):
            args = {}
        prompt = self._prompts.get(name)
        if prompt is None:
            self._audit.record(client.id, p.PROMPTS_GET, str(name), "not_found")
            return p.error(req_id, p.INVALID_PARAMS, f"unknown prompt: {name}")
        self._audit.record(client.id, p.PROMPTS_GET, name, "ok")
        return p.result(req_id, prompt.render(args))

    # -- accessors for the demo --
    def metrics_report(self) -> list[dict]:
        return self._metrics.report()

    @property
    def audit_log(self) -> AuditLog:
        return self._audit
