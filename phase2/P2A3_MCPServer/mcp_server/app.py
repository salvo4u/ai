"""FastAPI transport for the MCP server.

This is a thin layer over the framework-agnostic ``McpServer`` in dispatcher.py.
FastAPI handles the HTTP plumbing; the dispatcher does all the real work.

Endpoints:
  POST /mcp        -- one JSON-RPC request in the body, one JSON-RPC reply out.
                      Credentials come from the Authorization header (Bearer key).
  GET  /health     -- protocol version, capability counts, connected-client count.
  GET  /mcp/sse    -- a minimal Server-Sent Events stream, to show the SSE
                      mechanism FastAPI provides for the HTTP+SSE transport.

Run it:  uvicorn mcp_server.app:app --reload
"""
from __future__ import annotations

import asyncio
import json

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse

from . import protocol as p
from .bootstrap import build_server

app = FastAPI(title="MCP Knowledge Server", version="1.0.0")

# One server instance for the process. Its registries and telemetry live here.
server = build_server()


def _api_key(authorization: str | None) -> str | None:
    """Extract the key from an 'Authorization: Bearer <key>' header."""
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:]
    return authorization


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str | None = Header(default=None)) -> Response:
    """The main JSON-RPC endpoint (the 'streamable HTTP' style)."""
    raw = (await request.body()).decode("utf-8")
    reply = server.dispatch(raw, _api_key(authorization))
    # dispatch() already returns a JSON string, so pass it through untouched.
    return Response(content=reply, media_type="application/json")


@app.get("/health")
async def health() -> JSONResponse:
    return JSONResponse(server.health())


@app.get("/mcp/sse")
async def mcp_sse(authorization: str | None = Header(default=None)) -> StreamingResponse:
    """A minimal SSE stream.

    The full MCP HTTP+SSE transport opens a long-lived stream for server->client
    messages. Here we demonstrate the mechanism: authenticate, then stream the
    tool list followed by a 'ready' event. A real implementation would keep the
    stream open and push notifications over it.
    """
    try:
        client = server._auth.authenticate(_api_key(authorization))  # noqa: SLF001
    except p.McpError as e:
        return StreamingResponse(
            iter([f"event: error\ndata: {json.dumps({'code': e.code, 'message': e.message})}\n\n"]),
            media_type="text/event-stream",
        )

    async def events():
        reply = json.loads(server.dispatch(p.request(1, p.TOOLS_LIST), _api_key(authorization)))
        yield f"event: tools\ndata: {json.dumps(reply.get('result', {}))}\n\n"
        await asyncio.sleep(0)
        yield f"event: ready\ndata: {json.dumps({'client': client.id})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
