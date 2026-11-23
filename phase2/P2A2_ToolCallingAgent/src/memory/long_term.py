"""Long-term (persistent) user memory.

Facts are stored only when the agent can prove they were stated verbatim
by the user (enforced in the rememberExplicitFact tool). Retrieval is a
lightweight lexical overlap ranking that can later be replaced by vector
search.
"""


class LongTermMemory:
    """Retrieve user-scoped persistent facts relevant to a query.

    Parameters
    ----------
    repository:
        MemoryRepository that owns the durable fact storage.
    """

    def __init__(self, repository) -> None:
        self.repository = repository

    def relevant(self, user_id: str, query: str, limit: int = 8) -> list[dict]:
        """Return up to ``limit`` facts ordered by lexical overlap with ``query``.

        A simple term-intersection ranking is used as a baseline. Replace
        with embedding-based retrieval when a vector index is available.
        """
        # Lightweight lexical relevance baseline; replace with vector retrieval if needed.
        terms = set(query.lower().split())
        facts = self.repository.list_facts(user_id)
        ranked = sorted(
            facts,
            key=lambda f: len(terms.intersection(set(f.fact.lower().split()))),
            reverse=True,
        )
        return [
            {
                "id": f.id,
                "fact": f.fact,
                "evidence": f.evidence,
                "source_message_id": f.source_message_id,
            }
            for f in ranked[:limit]
            if not terms or terms.intersection(set(f.fact.lower().split()))
        ]
