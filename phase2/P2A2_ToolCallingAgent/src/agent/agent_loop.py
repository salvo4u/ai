"""Hand-written agent execution loop.

Implements the classic request → model decision → tool validation/execution
→ result injection cycle with a hard iteration cap. Independent tool calls
issued in the same model turn are executed concurrently via asyncio.gather.
Every LLM request, response, tool call and final answer is persisted as a
trace record for observability.
"""

import asyncio
import json
from src.config import settings


class AgentLoop:
    """Core agent loop that drives tool-using conversation turns.

    Parameters
    ----------
    llm:
        LLMService used for chat completions.
    context_manager:
        ContextManager that assembles the prompt under a token budget.
    summarizer:
        ConversationSummarizer used to compact older turns when the
        history exceeds the configured trigger length.
    """

    def __init__(self, llm, context_manager, summarizer) -> None:
        self.llm = llm
        self.context_manager = context_manager
        self.summarizer = summarizer

    async def run(
        self,
        *,
        user_id: str,
        conversation_id: str,
        query: str,
        repo,
        db,
        memory_repo,
        registry,
        emit=None,
    ) -> str:
        """Run a single user turn to completion.

        Steps performed:

        1. Load conversation history and optional running summary.
        2. If history is long, summarise older turns and keep only the most
           recent messages.
        3. Retrieve relevant long-term memory facts for the user.
        4. Iterate up to ``max_agent_iterations``:
           a. Build a token-budgeted message list.
           b. Call the LLM (possibly requesting tool calls).
           c. If no tools are requested, persist the answer and return.
           d. Otherwise execute all requested tools concurrently, record
              results, and feed them into the next iteration.
        5. On iteration cap, return a graceful partial answer.

        Parameters
        ----------
        user_id:
            Authenticated (or demo) user identifier.
        conversation_id:
            Target conversation; must already contain the current user message.
        query:
            The current user utterance (also available as the last message).
        repo:
            ConversationRepository for messages, summaries and traces.
        db:
            SQLAlchemy session (passed through for tool handlers).
        memory_repo:
            MemoryRepository for persistent facts.
        registry:
            ToolRegistry scoped to this user and conversation.
        emit:
            Optional async callback that receives SSE-style event dicts
            (token_allocation, tool_result, final, etc.).

        Returns
        -------
        str
            The final assistant answer that was also persisted.
        """
        all_messages = repo.messages(conversation_id)
        # Keep current user message out of history; it is injected once by ContextManager.
        history = [m for m in all_messages[:-1] if m.role in {"user", "assistant"}]
        summary_obj = repo.get_summary(conversation_id)
        summary = summary_obj.content if summary_obj else ""
        # Compact older messages before context assembly; summary keeps source message IDs.
        if len(history) > settings.summary_trigger_messages:
            older = history[:-settings.recent_message_count]
            summary = await self.summarizer.summarize(
                summary,
                [{"role": m.role, "content": m.content} for m in older],
            )
            repo.save_summary(conversation_id, summary, [m.id for m in older])
            history = history[-settings.recent_message_count:]
        recent = [{"role": m.role, "content": m.content} for m in history]
        from src.memory.long_term import LongTermMemory
        persistent = LongTermMemory(memory_repo).relevant(user_id, query, limit=12)
        tool_results: list[dict] = []
        tool_defs = registry.definitions()
        for iteration in range(1, settings.max_agent_iterations + 1):
            messages, allocation = self.context_manager.build(
                query, tool_defs, persistent, summary, recent, tool_results=tool_results
            )
            repo.add_trace(
                conversation_id,
                iteration,
                "llm_request",
                None,
                {"messages": messages, "allocation": allocation.as_dict()},
            )
            if emit:
                await emit(
                    {
                        "type": "token_allocation",
                        "iteration": iteration,
                        "allocation": allocation.as_dict(),
                    }
                )
            response = await self.llm.chat(messages, tool_defs)
            choice = response.choices[0].message
            usage = response.usage.model_dump() if response.usage else {}
            repo.add_trace(
                conversation_id,
                iteration,
                "llm_response",
                None,
                {"usage": usage, "finish_reason": response.choices[0].finish_reason},
            )
            if not choice.tool_calls:
                answer = choice.content or "I couldn't produce a response."
                repo.add_message(conversation_id, "assistant", answer)
                repo.add_trace(conversation_id, iteration, "final", None, {"answer": answer})
                if emit:
                    await emit({"type": "final", "answer": answer})
                return answer
            # Independent calls in the same model turn execute concurrently.
            results = await asyncio.gather(
                *(
                    registry.execute(tc.function.name, tc.function.arguments)
                    for tc in choice.tool_calls
                )
            )
            for tc, result in zip(choice.tool_calls, results):
                repo.add_trace(
                    conversation_id,
                    iteration,
                    "tool_call",
                    tc.function.name,
                    {"arguments": safe_json(tc.function.arguments)},
                )
                repo.add_trace(
                    conversation_id,
                    iteration,
                    "tool_result",
                    tc.function.name,
                    result,
                )
                tool_results.append({"tool": tc.function.name, "result": result})
                if emit:
                    await emit(
                        {
                            "type": "tool_result",
                            "tool": tc.function.name,
                            "result": result,
                            "iteration": iteration,
                        }
                    )
            # Feed tool messages directly into next cycle by retaining them as recent context.
            recent = [
                {"role": m["role"], "content": m.get("content", "")}
                for m in messages
                if m.get("role") in {"user", "assistant"}
            ][-12:]
            if iteration == settings.max_agent_iterations:
                answer = (
                    "I reached the maximum number of tool-calling iterations. "
                    "Here is what I could establish: "
                    + json.dumps(tool_results[-4:], ensure_ascii=False)
                )
                repo.add_message(conversation_id, "assistant", answer)
                repo.add_trace(
                    conversation_id,
                    iteration,
                    "iteration_cap",
                    None,
                    {"message": "Graceful termination"},
                )
                if emit:
                    await emit(
                        {"type": "final", "answer": answer, "reason": "iteration_cap"}
                    )
                return answer
        return "I couldn't complete the request."


def safe_json(value):
    """Parse a JSON string; on failure return a dict containing the raw text."""
    try:
        return json.loads(value)
    except Exception:
        return {"raw": value}
