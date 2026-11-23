"""Model-aware token counting with a conservative fallback.

Uses tiktoken when available and the model is known; otherwise estimates
tokens as roughly (character count + 2) // 3, which is intentionally
conservative for safety.
"""

import json

try:
    import tiktoken
except ImportError:
    tiktoken = None


class TokenCounter:
    """Count tokens for strings or arbitrary JSON-serialisable values.

    Parameters
    ----------
    model:
        OpenAI model name used to select the correct encoding. Falls back
        to cl100k_base when the model is unknown.
    """

    def __init__(self, model: str) -> None:
        try:
            self.encoding = tiktoken.encoding_for_model(model) if tiktoken else None
        except KeyError:
            self.encoding = tiktoken.get_encoding("cl100k_base") if tiktoken else None

    def count(self, value) -> int:
        """Return the number of tokens required to represent ``value``.

        Non-string values are first serialised with ``json.dumps``.
        """
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
        if self.encoding:
            return len(self.encoding.encode(text))
        # Conservative fallback; install tiktoken for model-aware counting.
        return max(1, (len(text) + 2) // 3)
