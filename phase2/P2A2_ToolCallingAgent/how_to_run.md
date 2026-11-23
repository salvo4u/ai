# Phase 2 — Conversational Knowledge Assistant

Runnable modular-monolith implementation of the Phase 2 README and assignment, using Python, FastAPI, SQLite/SQLAlchemy, Pydantic, OpenAI function calling, and tiktoken.

## What is implemented

- **Conversation API:** `POST /api/chat` streams SSE events; `GET /api/conversations/{id}`; `GET /api/conversations/{id}/trace`; `GET /api/memory/{user_id}`; `DELETE /api/memory/{user_id}/{fact_id}`.
- **Agent loop:** application-owned request → model decision → validation/execution → tool result → next model call. No framework agent abstraction. Hard iteration cap; independent calls in a turn run concurrently with `asyncio.gather`.
- **Eight tools:** `searchDocuments`, `getDocumentById`, `ragQuery`, `listRecentDocuments`, `getUserContext`, `createSummaryNote`, `scheduleFollowUp`, and `rememberExplicitFact`. All have JSON schemas, Pydantic validation, bounded execution, authorization checks where relevant, and structured errors.
- **Three memory layers:** active conversation messages, a rolling conversation summary, and cross-session persistent facts.
- **Explicit-memory boundary:** persistent facts can be written only when `evidence` is an exact substring of a user-authored message in the current conversation. Assistant-generated statements cannot be used as evidence. Facts retain evidence and source-message ID. Users can list and delete facts.
- **Context engineering:** model-aware token counting with `tiktoken`, reserved output capacity, per-section allocation, bounded retrieval, per-document truncation, compaction, and an observable allocation in SSE and trace records.
- **Observability:** every LLM iteration, tool request/result, allocation, usage response, final response, and iteration-cap event is persisted.

## Architecture / source layout

```text
src/
  api/chat.py                  # HTTP + SSE endpoints
  agent/                       # Orchestrator and hand-written agent loop
  tools/registry.py            # JSON schemas, validation, dispatch, tool handlers
  memory/                      # Working, summary retrieval, persistent memory
  context/                     # Token counting, budget, selector, compaction, summary
  services/                    # Conversation lifecycle and LLM provider
  repositories/                # SQLAlchemy persistence
  integrations/knowledge.py    # Phase 1 adapter contract + demo implementation
  models/                      # Pydantic DTOs and SQLAlchemy tables
```

## Run locally

Python 3.11 or newer is recommended.

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
# Set OPENAI_API_KEY in .env
uvicorn src.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API and `http://127.0.0.1:8000/health` for health status.

Example streaming request:

```bash
curl -N -X POST http://127.0.0.1:8000/api/chat \\
  -H 'Content-Type: application/json' \\
  -d '{"user_id":"demo-user","message":"Find the deployment documentation and summarize it."}'
```

SSE event types include `conversation`, `token_allocation`, `tool_result`, `final`, `done`, and `error`.

## Phase 1 integration

`src/integrations/knowledge.py` defines `KnowledgeAdapter`. The included `DemoKnowledgeAdapter` is deliberately only a runnable placeholder. Replace it with an adapter that delegates to the existing Phase 1 implementations:

- `P1A2_SematicSearch`: implement `search_documents(query, filters, limit)` by calling its existing embedding/vector-search flow.
- `P1A3_RAGChatBot`: wire the included `ragQuery` handler to its existing retrieval/prompt/answer flow. The demo adapter returns source material only; it does not pretend to be your production RAG implementation.
- Document store: implement `get_document(doc_id)` and `list_recent_documents(limit, since)` against the Phase 1 metadata/original-document store.

Then inject the production adapter in `ConversationService` instead of `DemoKnowledgeAdapter`. Do not copy Phase 1 retrieval code into the agent loop.

## Context policy

The configured context window is `MAX_CONTEXT_TOKENS`; `MAX_OUTPUT_TOKENS` is reserved before input is assembled. The allocator measures each section. On overflow, the eviction order is:

1. Old tool results (re-fetchable and often verbose).
2. Retrieved document content (retain IDs/metadata and truncate content where possible).
3. Oldest working-history turns (the running summary retains decisions and constraints).
4. Summary memory (trim only after recent turns and evidence).
5. Persistent memory (selected facts are retained as long as possible).

System instructions and the current query are never silently evicted. If required content still cannot fit, the request fails safely rather than sending an oversized prompt. Retrieval selection caps document/tool-result payloads and truncates an oversized individual document while preserving its metadata.

## Tests

```bash
pytest -q
```

Tests cover malformed tool arguments, the exact-quote persistent-memory gate, user-scoped deletion, budget eviction, and concurrent task execution.

## Important implementation notes / production hardening

- This is a runnable reference implementation, not a production deployment. Add authentication and derive `user_id` from the authenticated principal; do not trust a client-supplied user ID in a public deployment.
- `DemoKnowledgeAdapter` contains only two demo records. It does not call your Phase 1 vector DB.
- `listRecentDocuments` delegates to the adapter; connect it to a structured DB query, not vector similarity search.
- The sample user-context table can be populated by your identity/authorization integration. Its default context is a least-privilege demo profile with `documents:read`.
- For high concurrency, use PostgreSQL and a per-request/session database strategy. SQLite is selected to make local setup straightforward.
- Token counts are model-aware when `tiktoken` supports the configured model. The fallback is conservative estimation; keep `tiktoken` installed for acceptance testing.
- Add provider-specific retry/backoff, rate limiting, audit retention policy, and cost calculation before production use.
