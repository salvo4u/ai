"""Agent orchestration and execution loop.

Contains the hand-written agent loop (no third-party agent framework),
the orchestrator that wires LLM + context + summarizer, and the system
prompt that constrains the model to grounded, tool-aware behaviour.
"""
