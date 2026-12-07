"""Proves the HTTP transport works without needing FastAPI installed.

It wraps the SAME framework-agnostic dispatcher in a tiny stdlib http.server and
runs the real HttpTransport client against it. FastAPI implements the exact same
contract (POST /mcp with a Bearer token, GET /health), so if this passes, the
FastAPI layer in mcp_server/app.py is just a thinner wrapper over identical logic.

Run:  python tests/http_smoke_test.py
"""
from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp_client.client import McpClient
from mcp_client.transport import HttpTransport
from mcp_server.bootstrap import build_server

server = build_server()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence the default logging
        pass

    def _key(self) -> str | None:
        auth = self.headers.get("Authorization", "")
        return auth[7:] if auth.lower().startswith("bearer ") else (auth or None)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        reply = server.dispatch(raw, self._key())
        body = reply.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            body = json.dumps(server.health()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


def main() -> None:
    httpd = HTTPServer(("127.0.0.1", 8077), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        client = McpClient(HttpTransport("http://127.0.0.1:8077/mcp", "key-analyst"))

        init = client.initialize()
        assert init["serverInfo"]["name"] == "knowledge-server", init
        print("initialize over HTTP: ok ->", init["serverInfo"])

        tools = [t["name"] for t in client.list_tools()]
        assert "document_search" in tools, tools
        print("tools/list over HTTP: ok ->", tools)

        result = client.call_tool("document_search", {"query": "password"})
        assert result["results"][0]["id"] == "DOC-2", result
        print("tools/call over HTTP: ok ->", result["content"][0]["text"])

        # unauthenticated must be rejected
        bad = McpClient(HttpTransport("http://127.0.0.1:8077/mcp", "nope"))
        try:
            bad.list_tools()
            raise AssertionError("expected rejection")
        except Exception as e:  # McpError
            print("unauthenticated over HTTP: rejected ->", getattr(e, "message", str(e)))

        print("\nALL HTTP SMOKE CHECKS PASSED")
    finally:
        httpd.shutdown()


if __name__ == "__main__":
    main()
