"""Conversation lifecycle service.

Owns the high-level flow for a single chat turn: resolve or create the
conversation, persist the user message, construct a user-scoped tool
registry, run the agent orchestrator, and return the final answer.
"""

from sqlalchemy.orm import Session
from src.repositories.conversation_repository import ConversationRepository
from src.repositories.memory_repository import MemoryRepository
from src.integrations.knowledge import DemoKnowledgeAdapter
from src.tools.registry import ToolRegistry
from src.agent.orchestrator import AgentOrchestrator
from src.config import settings


class ConversationService:
    """Coordinate a full chat turn from HTTP request to assistant answer.

    Parameters
    ----------
    db:
        Request-scoped SQLAlchemy session.
    knowledge:
        Optional KnowledgeAdapter; defaults to the demo implementation.
    orchestrator:
        Optional pre-built AgentOrchestrator (useful for tests).
    """

    def __init__(
        self,
        db: Session,
        knowledge=None,
        orchestrator=None,
    ) -> None:
        self.db = db
        self.repo = ConversationRepository(db)
        self.memory_repo = MemoryRepository(db)
        self.knowledge = knowledge or DemoKnowledgeAdapter()
        self.orchestrator = orchestrator or AgentOrchestrator()

    async def chat(
        self,
        user_id: str,
        message: str,
        conversation_id: str | None,
        emit=None,
    ) -> tuple[str, str]:
        """Process one user message and return (conversation_id, answer).

        Raises PermissionError if the supplied conversation_id belongs to a
        different user. Emits SSE events via the optional ``emit`` callback.
        """
        conversation = self.repo.get(conversation_id) if conversation_id else None
        if conversation and conversation.user_id != user_id:
            raise PermissionError("Conversation does not belong to this user")
        if not conversation:
            conversation = self.repo.create(user_id)
        user_message = self.repo.add_message(conversation.id, "user", message)
        if emit:
            await emit({"type": "conversation", "conversation_id": conversation.id})
        registry = ToolRegistry(
            self.db,
            user_id,
            self.knowledge,
            self.repo.messages(conversation.id),
        )
        answer = await self.orchestrator.run(
            user_id=user_id,
            conversation_id=conversation.id,
            query=message,
            repo=self.repo,
            db=self.db,
            memory_repo=self.memory_repo,
            registry=registry,
            emit=emit,
        )
        return conversation.id, answer
