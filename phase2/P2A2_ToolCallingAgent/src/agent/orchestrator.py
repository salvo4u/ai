"""High-level wiring of LLM, context manager, summariser, and agent loop.

AgentOrchestrator is the single entry point used by ConversationService.
It constructs the supporting components once and delegates each user turn
to AgentLoop.run.
"""

from src.context.token_counter import TokenCounter
from src.context.budget import TokenBudgetManager
from src.context.context_manager import ContextManager
from src.context.summarizer import ConversationSummarizer
from src.agent.agent_loop import AgentLoop
from src.services.llm_service import LLMService
from src.config import settings


class AgentOrchestrator:
    """Assemble and run a fully configured agent for a single user turn.

    Parameters
    ----------
    llm:
        Optional pre-built LLMService. When omitted a new instance is created
        from the current settings (OpenAI client if an API key is present).
    """

    def __init__(self, llm: LLMService | None = None) -> None:
        self.llm = llm or LLMService()
        counter = TokenCounter(settings.openai_model)
        budget = TokenBudgetManager(
            settings.max_context_tokens,
            settings.max_output_tokens,
            counter,
        )
        self.context = ContextManager(budget)
        self.summarizer = ConversationSummarizer(self.llm)
        self.loop = AgentLoop(self.llm, self.context, self.summarizer)

    async def run(self, **kwargs):
        """Execute one agent turn and return the final assistant answer.

        All keyword arguments are forwarded unchanged to AgentLoop.run.
        """
        return await self.loop.run(**kwargs)
