# MCP Knowledge Server (Python + FastAPI)

Expose a ticket-triage service and a knowledge agent as an **MCP server** so any
MCP-compatible client can use them without custom glue code, and build a
**client** that discovers and consumes them. This is the Python port of the
Java version, using **FastAPI** for the HTTP transport.

The design keeps all the business logic **framework-agnostic** (pure standard
library): the dispatcher, tools, auth, rate limiting, and telemetry don't import
FastAPI at all. FastAPI is a thin layer on top that handles HTTP. Because of
that, the in-process demo and the client run with **nothing but the standard
library** — only the HTTP *server* needs FastAPI.

---

## Run it

```bash
# 1) In-process end-to-end demo (standard library only — no install needed)
python demo.py
#    or: ./run.sh demo

# 2) Real stdio transport (one JSON request per line)
echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
  | python -m mcp_server.stdio_server key-analyst

# 3) Prove the HTTP contract with the stdlib (no FastAPI needed)
./run.sh http

# 4) The real FastAPI server
pip install -r requirements.txt
uvicorn mcp_server.app:app --port 8000      # or: ./run.sh serve
```

Once the FastAPI server is up:

```bash
curl -s localhost:8000/health

curl -s localhost:8000/mcp \
  -H 'Authorization: Bearer key-analyst' \
  -H 'Content-Type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call",
       "params":{"name":"document_search","arguments":{"query":"refund"}}}'
```

The client's `HttpTransport` uses only `urllib`, so you can point `McpClient`
at `http://localhost:8000/mcp` with zero third-party dependencies.

---

## The one idea: tools vs resources vs prompts

MCP is a standard way for a client to ask a server "what can you do?" and then
use it. A server exposes three kinds of thing, and getting the distinction right
is the whole game (see `docs/tools-vs-resources-vs-prompts.md`):

| Primitive    | Who triggers it | Example here                           |
|--------------|-----------------|----------------------------------------|
| **Tool**     | the **model**   | `document_search`, `ticket_triage`     |
| **Resource** | the **client**  | `docs://collection`, `stats://usage`   |
| **Prompt**   | the **user**    | `triage_ticket`, `summarize_documents` |

A tool *does* something, a resource *is* something you read, a prompt is a
template a person picks.

---

## How it fits together

![HLD](docs/hld.png)

- **Client side** — the agent loop asks the **router** for a tool; the router
  asks each **MCP client** what its server exposes. Nothing is hardcoded.
- **Transport** — **stdio** (local subprocess) or **HTTP + SSE** via **FastAPI**.
  Both reduce to "send one request, get one reply," so the core doesn't care.
- **MCP server** — one `dispatch()` parses, authenticates, routes, and turns any
  failure into a structured error, wrapping every call in **auth + scopes, rate
  limiting, audit log, metrics**.
- **Backend** — tools call the stand-in `KnowledgeService` (Projects 1 & 2). If
  it's down, the tool returns a clean error instead of crashing the server.

### What happens on a single call

![architecture](docs/architecture.png)

Every `tools/call` runs the same pipeline, and any step can stop early with a
structured error:

![LLD](docs/lld.png)

1. parse the JSON-RPC request
2. **authenticate** — no valid key, no access
3. route by method
4. **authorize** — the caller must hold the tool's required scope
5. **rate limit** — cost-weighted token bucket (writes cost more)
6. **validate** — reject malformed arguments
7. **execute** the tool
8. call the backend (structured error if it's down)

Metrics and the audit log are recorded on **every** call.

---

## What the demo proves

`python demo.py` shows each requirement working for real: the initialize
handshake, dynamic discovery, calling a tool / reading a resource / getting a
prompt, a search-only client **blocked** from writing, a bad key **rejected**,
malformed args **rejected**, a free-tier client **rate-limited**, the backend
going down returning a **structured error**, two servers' tool-name collision
**namespaced**, plus `/health`, the full **audit log**, and per-tool
**p50/p95/p99 metrics**.

`./run.sh http` additionally spins up a real socket server (stdlib) and runs the
`HttpTransport` client against it, proving the exact HTTP contract FastAPI serves.

---

## Project layout

```
mcp-knowledge-server-py/
├── requirements.txt           # fastapi + uvicorn (server only)
├── run.sh                     # demo | stdio | http | serve
├── demo.py                    # in-process end-to-end walkthrough
├── mcp_server/
│   ├── protocol.py            # JSON-RPC helpers, method names, error codes
│   ├── knowledge_service.py   # stand-in for Projects 1 & 2 (+ outage switch)
│   ├── tools/                 # one file per tool: schema + validate + handle
│   ├── resources.py           # URI-addressable readable context
│   ├── prompts.py             # user-invoked templates
│   ├── auth.py                # authN + per-tool authZ
│   ├── rate_limiter.py        # tiered, cost-weighted token bucket
│   ├── telemetry.py           # audit log + metrics
│   ├── dispatcher.py          # McpServer core (framework-agnostic)
│   ├── bootstrap.py           # wires a server + demo keys
│   ├── app.py                 # FastAPI: POST /mcp, GET /health, GET /mcp/sse
│   └── stdio_server.py        # real stdio transport
├── mcp_client/
│   ├── transport.py           # Transport, InProcessTransport, HttpTransport (urllib)
│   ├── client.py              # handshake + dynamic discovery
│   ├── multi_server.py        # multiple servers + name collisions
│   └── agent_loop.py          # wired into Project 2's loop (stand-in)
├── tests/
│   └── http_smoke_test.py     # stdlib HTTP proof of the transport contract
└── docs/
    ├── hld.png / lld.png / architecture.png
    ├── tool-catalog.md
    ├── versioning-strategy.md
    └── tools-vs-resources-vs-prompts.md
```

---

## Where this is simplified (and what a real build adds)

- A small `protocol.py` replaces the **official MCP Python SDK**. Use the SDK in
  real life; hand-rolling the protocol wastes the time meant for schema design.
- `KnowledgeService` is an in-memory stand-in for Projects 1 & 2.
- Auth is static API keys; a real server would use OAuth / signed tokens.
- The SSE endpoint (`GET /mcp/sse`) demonstrates the mechanism; a full HTTP+SSE
  transport keeps the stream open to push server→client notifications.

Everything security-relevant — authentication, per-tool scopes, rate limiting,
validation, structured errors, audit, graceful degradation — is implemented, not
stubbed, and verified by `demo.py` and `tests/http_smoke_test.py`.
