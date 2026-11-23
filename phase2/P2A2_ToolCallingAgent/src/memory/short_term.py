"""Short-term (working) memory: the most recent conversation turns.

Loaded on every agent turn and truncated to a configurable count after
summarisation of older history.
"""


class ShortTermMemory:
    """Provide the most recent messages for a conversation.

    Parameters
    ----------
    repo:
        ConversationRepository used to load messages.
    recent_count:
        Maximum number of messages to return (newest first is not applied;
        chronological order is preserved).
    """

    def __init__(self, repo, recent_count: int) -> None:
        self.repo = repo
        self.recent_count = recent_count

    def load(self, conversation_id: str) -> list[dict]:
        """Return the last ``recent_count`` messages as serialisable dicts."""
        messages = self.repo.messages(conversation_id)
        return [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages[-self.recent_count:]
        ]
