"""Rolling conversation summarisation.

When the active history exceeds a configurable length, older turns are
folded into a running summary that preserves user constraints, decisions,
open tasks and identifiers while discarding low-value chatter.
"""

from src.services.llm_service import LLMService


class ConversationSummarizer:
    """Produce or update a concise, faithful conversation summary.

    Parameters
    ----------
    llm:
        LLMService used for the summarisation completion.
    """

    def __init__(self, llm: LLMService) -> None:
        self.llm = llm

    async def summarize(self, previous: str, messages: list[dict]) -> str:
        """Update the running summary with a batch of older messages.

        The prompt explicitly asks the model to:
        - preserve explicit user constraints / preferences
        - retain decisions and their rationale
        - keep active tasks and unresolved questions
        - record identifiers and provenance
        - never promote assistant guesses to facts

        Parameters
        ----------
        previous:
            Existing summary text (may be empty).
        messages:
            List of ``{"role": ..., "content": ...}`` dicts to fold in.

        Returns
        -------
        str
            The updated summary.
        """
        prompt = (
            "Update the running conversation summary. "
            "Preserve explicit user constraints/preferences, decisions with rationale, "
            "active tasks, unresolved questions, identifiers and provenance. "
            "Do not promote assistant guesses to facts. Keep it concise.\n\n"
            "Previous summary:\n"
            + (previous or "(none)")
            + "\n\nOlder messages:\n"
            + "\n".join(f"{m['role']}: {m['content']}" for m in messages)
        )
        return await self.llm.complete_text(
            prompt,
            system=(
                "You maintain faithful conversation summaries. "
                "Distinguish user-stated facts from assistant suggestions."
            ),
        )
