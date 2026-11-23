"""Token budget allocation and priority-based eviction.

Reserves capacity for the model completion first, then packs input
sections. When the total exceeds the input budget, lower-priority
sections are truncated or dropped according to an explicit priority list.
"""

from dataclasses import dataclass, asdict
from src.context.token_counter import TokenCounter


@dataclass
class Allocation:
    """Per-section token counts after fitting, plus budget totals.

    Used both for observability (SSE events / traces) and for debugging
    context-assembly decisions.
    """

    system: int = 0
    tools: int = 0
    persistent_memory: int = 0
    summary_memory: int = 0
    recent_turns: int = 0
    retrieved_documents: int = 0
    tool_results: int = 0
    current_query: int = 0
    input_budget: int = 0
    reserved_output: int = 0
    total_input: int = 0

    def as_dict(self) -> dict:
        """Return a plain dict suitable for JSON serialisation."""
        return asdict(self)


class TokenBudgetManager:
    """Reserves output first; then trims lowest-priority context first.

    Parameters
    ----------
    max_context:
        Total tokens available for the whole request (input + output).
    max_output:
        Tokens reserved exclusively for the completion.
    counter:
        TokenCounter used to measure each section.
    """

    def __init__(self, max_context: int, max_output: int, counter: TokenCounter) -> None:
        self.max_context = max_context
        self.max_output = max_output
        self.counter = counter
        self.input_budget = max_context - max_output

    def count(self, value) -> int:
        """Delegate to the underlying TokenCounter."""
        return self.counter.count(value)

    def fit(self, sections: dict[str, str], priorities: list[str]):
        """Fit ``sections`` into the input budget by truncating in priority order.

        Parameters
        ----------
        sections:
            Mapping of section name → text content.
        priorities:
            Ordered list of section names to consider for eviction
            (first = lowest priority / first to be trimmed).

        Returns
        -------
        tuple[dict[str, str], Allocation]
            The (possibly truncated) sections and the resulting allocation.

        Raises
        ------
        ValueError
            If even after maximal truncation the required sections still
            exceed the input budget.
        """
        fitted = dict(sections)
        # Eviction order is explicit: tool results, docs, old turns, summary, memory.
        for key in priorities:
            total = sum(self.count(v) for v in fitted.values())
            if total <= self.input_budget:
                break
            if key not in fitted:
                continue
            excess = total - self.input_budget
            tokens = self.count(fitted[key])
            if tokens <= excess:
                fitted[key] = ""
            else:
                # Find the longest prefix that makes the complete prompt fit.
                text = fitted[key]
                low, high, best = 0, len(text), ""
                while low <= high:
                    mid = (low + high) // 2
                    candidate = text[:mid] + (" [truncated]" if mid < len(text) else "")
                    candidate_total = total - self.count(text) + self.count(candidate)
                    if candidate_total <= self.input_budget:
                        best = candidate
                        low = mid + 1
                    else:
                        high = mid - 1
                fitted[key] = best
        total = sum(self.count(v) for v in fitted.values())
        if total > self.input_budget:
            raise ValueError(
                "Required prompt sections exceed input budget; "
                "reduce system prompt or clarify request"
            )
        allocation = Allocation(
            **{k: self.count(v) for k, v in fitted.items() if k in Allocation.__dataclass_fields__}
        )
        allocation.input_budget = self.input_budget
        allocation.reserved_output = self.max_output
        allocation.total_input = total
        return fitted, allocation
