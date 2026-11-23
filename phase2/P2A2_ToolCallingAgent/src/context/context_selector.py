"""Bounded retrieval selection for tool results and documents.

Documents are kept whole when they fit; otherwise content is truncated
while preserving identifiers and metadata. Newest tool results are
preferred, but chronological order is restored in the final prompt.
"""

import json


class ContextSelector:
    """Select and truncate tool-result / document payloads to a token budget.

    Parameters
    ----------
    counter:
        TokenCounter used for size measurement.
    max_tokens:
        Soft upper bound on the total tokens devoted to tool results.
    """

    def __init__(self, counter, max_tokens: int) -> None:
        self.counter = counter
        self.max_tokens = max_tokens

    def select_tool_results(self, results: list[dict]) -> list[dict]:
        """Return a subset of ``results`` that fits inside ``max_tokens``.

        Newest results are considered first. Individual oversized documents
        are truncated (metadata kept, content prefix retained and marked
        truncated). The returned list preserves chronological order.
        """
        remaining = self.max_tokens
        selected = []
        # Newest results first, but preserve chronological order in the final prompt.
        for item in reversed(results):
            result = item.get("result", {})
            data = result.get("data") if isinstance(result, dict) else None
            if result.get("ok") and (isinstance(data, list) or isinstance(data, dict)):
                is_single = isinstance(data, dict)
                documents = [data] if is_single else data
                kept = []
                for doc in documents:
                    if remaining <= 0:
                        break
                    candidate = dict(doc) if isinstance(doc, dict) else {"value": doc}
                    cost = self.counter.count(candidate)
                    if cost <= remaining:
                        kept.append(candidate)
                        remaining -= cost
                        continue
                    # Oversized single document: preserve identifiers/metadata and fit a content prefix.
                    content = str(candidate.get("content", candidate.get("text", "")))
                    metadata = {k: v for k, v in candidate.items() if k not in {"content", "text"}}
                    low, high, best = 0, len(content), ""
                    while low <= high:
                        mid = (low + high) // 2
                        trial = {
                            **metadata,
                            "content": content[:mid] + (" [truncated]" if mid < len(content) else ""),
                        }
                        if self.counter.count(trial) <= remaining:
                            best = trial["content"]
                            low = mid + 1
                        else:
                            high = mid - 1
                    if best:
                        kept.append({**metadata, "content": best, "truncated": True})
                        remaining -= self.counter.count(
                            {**metadata, "content": best, "truncated": True}
                        )
                    break
                selected_data = kept[0] if is_single and kept else (None if is_single else kept)
                cloned = {**item, "result": {**result, "data": selected_data}}
                selected.append(cloned)
            else:
                cost = self.counter.count(item)
                if cost <= remaining:
                    selected.append(item)
                    remaining -= cost
        return list(reversed(selected))
