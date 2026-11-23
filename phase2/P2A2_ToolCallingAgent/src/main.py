"""FastAPI application entry point.

Creates the ASGI app, registers the chat API router, initialises the
database schema on startup, and exposes a simple health check.
"""

from fastapi import FastAPI
from src.api.chat import router
from src.db import init_db

app = FastAPI(
    title="Phase 2 Conversational Knowledge Assistant",
    version="1.0.0",
    description=(
        "Tool-using conversational agent with multi-layer memory, "
        "token-budgeted context assembly, and pluggable knowledge retrieval."
    ),
)
app.include_router(router)


@app.on_event("startup")
def startup() -> None:
    """Create database tables if they do not already exist."""
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe used by local development and deployment health checks."""
    return {"status": "ok"}
