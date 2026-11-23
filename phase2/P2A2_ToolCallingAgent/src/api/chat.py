"""FastAPI routes for chat, conversation inspection and memory management.

The primary endpoint ``POST /api/chat`` streams Server-Sent Events so the
client can observe token allocation, tool results and the final answer in
real time.
"""

import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import select
from src.db import get_db
from src.models.schemas import ChatRequest
from src.models.tables import Conversation
from src.repositories.conversation_repository import ConversationRepository
from src.repositories.memory_repository import MemoryRepository
from src.services.conversation_service import ConversationService

router = APIRouter(prefix="/api")


def sse(event: dict) -> str:
    """Format a dict as a single Server-Sent Event data line."""
    return "data: " + json.dumps(event, ensure_ascii=False, default=str) + "\n\n"


@router.post("/chat")
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """Stream a chat turn as Server-Sent Events.

    Event types emitted:
    - conversation – conversation_id assigned / confirmed
    - token_allocation – per-iteration budget snapshot
    - tool_result – outcome of each tool call
    - final – assistant answer
    - done – terminal event with conversation_id and answer
    - error – structured failure
    """

    async def event_stream():
        queue: asyncio.Queue = asyncio.Queue()

        async def emit(event):
            await queue.put(event)

        async def work():
            try:
                service = ConversationService(db)
                conversation_id, answer = await service.chat(
                    request.user_id,
                    request.message,
                    request.conversation_id,
                    emit=emit,
                )
                await queue.put(
                    {
                        "type": "done",
                        "conversation_id": conversation_id,
                        "answer": answer,
                    }
                )
            except PermissionError as exc:
                await queue.put(
                    {"type": "error", "code": "FORBIDDEN", "message": str(exc)}
                )
            except Exception as exc:
                await queue.put(
                    {"type": "error", "code": "CHAT_FAILED", "message": str(exc)}
                )
            finally:
                await queue.put(None)

        task = asyncio.create_task(work())
        while True:
            item = await queue.get()
            if item is None:
                break
            yield sse(item)
        await task

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    """Return the full message history and optional summary for a conversation."""
    repo = ConversationRepository(db)
    conversation = repo.get(conversation_id)
    if not conversation:
        raise HTTPException(404, "Conversation not found")
    summary = repo.get_summary(conversation_id)
    return {
        "id": conversation.id,
        "user_id": conversation.user_id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at,
            }
            for m in repo.messages(conversation_id)
        ],
        "summary": summary.content if summary else None,
    }


@router.get("/conversations/{conversation_id}/trace")
def get_trace(conversation_id: str, db: Session = Depends(get_db)):
    """Return the ordered list of tool-trace records for debugging / audit."""
    repo = ConversationRepository(db)
    if not repo.get(conversation_id):
        raise HTTPException(404, "Conversation not found")
    return {
        "conversation_id": conversation_id,
        "iterations": [
            {
                "id": t.id,
                "iteration": t.iteration,
                "kind": t.kind,
                "name": t.name,
                "payload": t.payload,
                "created_at": t.created_at,
            }
            for t in repo.trace(conversation_id)
        ],
    }


@router.get("/memory/{user_id}")
def get_memory(user_id: str, db: Session = Depends(get_db)):
    """List all persistent memory facts belonging to the given user."""
    facts = MemoryRepository(db).list_facts(user_id)
    return [
        {
            "id": f.id,
            "user_id": f.user_id,
            "fact": f.fact,
            "evidence": f.evidence,
            "source_message_id": f.source_message_id,
            "created_at": f.created_at,
        }
        for f in facts
    ]


@router.delete("/memory/{user_id}/{fact_id}")
def delete_memory(user_id: str, fact_id: str, db: Session = Depends(get_db)):
    """Delete a single memory fact; returns 404 if not found or not owned."""
    if not MemoryRepository(db).delete_fact(user_id, fact_id):
        raise HTTPException(404, "Memory fact not found")
    return {"deleted": True, "fact_id": fact_id}
