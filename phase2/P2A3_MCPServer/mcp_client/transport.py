"""How a client's bytes reach a server and come back.

MCP defines two standard transports:
  * stdio -- client launches the server as a subprocess, talks over stdin/stdout.
             Best for local tools and desktop apps.
  * HTTP + SSE -- client talks to a server over the network. Best for remote,
             shared, or multi-tenant servers.

Both reduce to the same contract: send one request string, get one reply string.
Credentials live in the transport config (like an Authorization header), not in
the JSON-RPC body.

``HttpTransport`` uses only the standard library (urllib), so the client has no
third-party dependencies even though the server runs on FastAPI.
"""
from __future__ import annotations

import urllib.request
from abc import ABC, abstractmethod


class Transport(ABC):
    @abstractmethod
    def send(self, json_request: str) -> str:
        """Send a raw JSON-RPC request and return the raw JSON-RPC reply."""


class InProcessTransport(Transport):
    """Runs client and server in the same process -- used by the demo."""

    def __init__(self, server, api_key: str):
        self._server = server
        self._api_key = api_key

    def send(self, json_request: str) -> str:
        return self._server.dispatch(json_request, self._api_key)


class HttpTransport(Transport):
    """Talks to the FastAPI server over HTTP. Stdlib only (urllib)."""

    def __init__(self, url: str, api_key: str):
        self._url = url
        self._api_key = api_key

    def send(self, json_request: str) -> str:
        req = urllib.request.Request(
            self._url,
            data=json_request.encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            return resp.read().decode("utf-8")
