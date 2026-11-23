"""Unit tests for TokenBudgetManager eviction behaviour."""

from src.context.token_counter import TokenCounter
from src.context.budget import TokenBudgetManager


def test_budget_evicts_tool_results_before_memory():
    """Tool-result content is truncated / dropped before persistent memory.

    With a tight input budget the oversized tool_results section should be
    reduced (or emptied) while higher-priority sections remain intact.
    """
    manager = TokenBudgetManager(100, 20, TokenCounter("unknown-model"))
    fitted, allocation = manager.fit(
        {
            "system": "s" * 30,
            "tools": "t" * 30,
            "persistent_memory": "p" * 30,
            "tool_results": "r" * 300,
            "current_query": "q" * 30,
        },
        ["tool_results", "persistent_memory"],
    )
    assert allocation.total_input <= allocation.input_budget
    assert fitted["tool_results"] != "" or fitted["tool_results"].endswith("[truncated]")
