"""Context engineering utilities.

Token counting, budget allocation, section prioritisation / eviction,
bounded tool-result selection, and conversation summarisation live here.
These components keep the prompt inside the configured context window while
preserving the most important evidence and recent turns.
"""
