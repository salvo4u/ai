"""Boots a server + client in one process and walks through every feature.

Runs with the standard library only (no FastAPI needed) so you can verify the
logic anywhere:  python demo.py
"""
from __future__ import annotations

import json

from mcp_client.agent_loop import AgentLoop
from mcp_client.client import McpClient
from mcp_client.multi_server import MultiServerRouter
from mcp_client.transport import InProcessTransport
from mcp_server import protocol as p
from mcp_server.auth import AuthService, Client
from mcp_server.bootstrap import build_server
from mcp_server.knowledge_service import KnowledgeService
from mcp_server.rate_limiter import RateLimiter
from mcp_server.telemetry import AuditLog, Metrics
from mcp_server.dispatcher import McpServer
from mcp_server.tools.document_search import DocumentSearchTool


def section(title: str) -> None:
    print(f"\n==== {title} ====")


def show(obj) -> None:
    print(json.dumps(obj, indent=2))


def expect_error(fn) -> None:
    try:
        fn()
        print("  (unexpected success)")
    except p.McpError as e:
        print(f"  rejected: error {e.code} - {e.message}")


def main() -> None:
    svc = KnowledgeService()
    server = build_server(svc=svc)

    analyst = McpClient(InProcessTransport(server, "key-analyst"))

    section("1. INITIALIZE (handshake + capability negotiation)")
    show(analyst.initialize())

    section("2. DISCOVER capabilities dynamically (nothing hardcoded)")
    print("tools:    ", [t["name"] for t in analyst.list_tools()])
    print("resources:", [r["uri"] for r in analyst.list_resources()])
    print("prompts:  ", [pr["name"] for pr in analyst.list_prompts()])

    section("3. CALL a tool (document_search)")
    show(analyst.call_tool("document_search", {"query": "refund"}))

    section("4. READ a resource (stats://usage)")
    show(analyst.read_resource("stats://usage"))

    section("5. GET a prompt template (triage_ticket)")
    show(analyst.get_prompt("triage_ticket", {"ticket": "I was charged twice, urgent!"}))

    section("6. AUTHORIZATION: reader (search-only) tries a write tool")
    reader = McpClient(InProcessTransport(server, "key-reader"))
    reader.initialize()
    expect_error(lambda: reader.call_tool("create_summary_note", {"title": "x", "content": "y"}))

    section("7. AUTHENTICATION: bad API key reaches nothing")
    anon = McpClient(InProcessTransport(server, "bad-key"))
    expect_error(anon.initialize)

    section("8. VALIDATION: malformed arguments are rejected")
    expect_error(lambda: analyst.call_tool("document_search", {"query": ""}))

    section("9. RATE LIMITING: free tier hammering a write tool")
    freebie = McpClient(InProcessTransport(server, "key-freebie"))
    freebie.initialize()
    for i in range(1, 4):
        try:
            freebie.call_tool("ticket_triage", {"subject": f"s{i}", "body": "b"})
            print(f"  call {i} -> ok")
        except p.McpError as e:
            print(f"  call {i} -> error {e.code} {e.message}")

    section("10. GRACEFUL DEGRADATION: backend goes down mid-flight")
    svc.set_up(False)
    expect_error(lambda: analyst.call_tool("document_search", {"query": "refund"}))
    svc.set_up(True)

    section("11. MULTI-SERVER + tool-name COLLISION handling")
    svc2 = KnowledgeService()
    auth2 = AuthService()
    auth2.add_key("key2", Client("analyst", frozenset({"search", "read"}), "pro"))
    server2 = McpServer("archive-server", auth2, RateLimiter(), AuditLog(), Metrics())
    server2.add_tool(DocumentSearchTool(svc2))  # same tool name -> collision

    router = (
        MultiServerRouter()
        .add(McpClient(InProcessTransport(server, "key-analyst")))
        .add(McpClient(InProcessTransport(server2, "key2")))
        .build_routing_table()
    )
    print("merged tools (collisions namespaced):", router.tool_names())

    section("12. AGENT LOOP using only discovered tools")
    one_server = (
        MultiServerRouter()
        .add(McpClient(InProcessTransport(server, "key-analyst")))
        .build_routing_table()
    )
    loop = AgentLoop(one_server)
    print("  goal: 'find refund policy' ->", loop.handle("find refund policy"))
    print("  goal: 'triage this ticket'  ->", loop.handle("triage this ticket"))

    section("13. HEALTH endpoint")
    show(server.health())

    section("14. AUDIT LOG (every invocation)")
    for e in server.audit_log.entries:
        print("  " + str(e))

    section("15. PER-TOOL METRICS")
    for m in server.metrics_report():
        print("  " + json.dumps(m))


if __name__ == "__main__":
    main()
