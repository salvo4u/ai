"""Unified memory retrieval facade.

Combines long-term facts, the rolling conversation summary and the most
recent turns into a single dictionary that the context manager consumes.
"""

from src.memory.long_term import LongTermMemory
from src.memory.short_term import ShortTermMemory


class MemoryRetriever:
    """Retrieve all memory layers needed for a single agent turn.

    Parameters
    ----------
    memory_repo:
        MemoryRepository for persistent facts.
    conversation_repo:
        ConversationRepository for messages and summaries.
    recent_count:
        How many recent turns ShortTermMemory should keep.
    """

    def __init__(self, memory_repo, conversation_repo, recent_count: int) -> None:
        self.long_term = LongTermMemory(memory_repo)
        self.short_term = ShortTermMemory(conversation_repo, recent_count)

    def retrieve(self, user_id: str, conversation_id: str, query: str) -> dict:
        """Return a dict with keys ``persistent``, ``summary`` and ``recent``."""
        summary_obj = self.short_term.repo.get_summary(conversation_id)
        return {
            "persistent": self.long_term.relevant(user_id, query),
            "summary": summary_obj.content if summary_obj else "",
            "recent": self.short_term.load(conversation_id),
        }
