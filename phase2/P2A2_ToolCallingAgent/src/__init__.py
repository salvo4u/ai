"""Phase 2 Conversational Knowledge Assistant.

This package implements a modular-monolith conversational agent that combines:
- Tool-using LLM agent loop with explicit iteration control
- Multi-layer memory (short-term, summary, long-term/persistent)
- Token-budgeted context assembly and compaction
- Document knowledge retrieval via a pluggable adapter
- Observability via SSE streaming and persisted tool traces

The public HTTP surface is defined in ``src.api.chat`` and the application
entry point is ``src.main:app``.
"""
