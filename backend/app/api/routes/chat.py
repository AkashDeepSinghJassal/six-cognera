"""Chat endpoint with SSE streaming and decision memory persistence."""
from __future__ import annotations
import json
import uuid
from datetime import datetime
from typing import Optional, AsyncGenerator
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import ChatSession, ChatMessage, DecisionMemory
from app.agents.orchestrator import run_agent

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    filters: Optional[dict] = None


class SessionCreate(BaseModel):
    title: Optional[str] = None


@router.post("/sessions")
async def create_session(body: SessionCreate, db: AsyncSession = Depends(get_db)):
    session = ChatSession(session_id=str(uuid.uuid4()), title=body.title or "New Chat")
    db.add(session)
    await db.commit()
    return {"session_id": session.session_id, "title": session.title}


@router.get("/sessions")
async def list_sessions(db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(select(ChatSession).order_by(ChatSession.updated_at.desc()).limit(50))
    return [{"session_id": s.session_id, "title": s.title, "updated_at": s.updated_at} for s in rows]


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, db: AsyncSession = Depends(get_db)):
    rows = await db.scalars(
        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)
    )
    return [{"id": m.id, "role": m.role, "content": m.content, "citations": m.citations, "created_at": m.created_at} for m in rows]


@router.post("/stream")
async def chat_stream(body: ChatRequest, db: AsyncSession = Depends(get_db)):
    """Run the agent debate loop and stream the final answer + metadata as SSE."""
    session_id = body.session_id or str(uuid.uuid4())

    # Persist user message
    db.add(ChatMessage(session_id=session_id, role="user", content=body.message))

    async def event_stream() -> AsyncGenerator[str, None]:
        # Run full agent graph
        state = await run_agent(body.message, session_id=session_id, filters=body.filters)

        # Stream debate trail events first
        for step in state.get("debate_trail", []):
            event = {"type": "debate_step", "agent": step["agent"], "content": step["content"]}
            yield f"data: {json.dumps(event)}\n\n"

        # Stream final answer word by word
        answer = state.get("final_answer", "No answer generated.")
        for word in answer.split(" "):
            event = {"type": "token", "content": word + " "}
            yield f"data: {json.dumps(event)}\n\n"

        # Send citations + quiz data
        meta_event = {
            "type": "done",
            "citations": state.get("citations", []),
            "quiz": state.get("quiz_output"),
            "session_id": session_id,
        }
        yield f"data: {json.dumps(meta_event)}\n\n"

        # Persist assistant message + decision memory
        db.add(ChatMessage(
            session_id=session_id,
            role="assistant",
            content=answer,
            citations=state.get("citations", []),
        ))
        db.add(DecisionMemory(
            session_id=session_id,
            user_question=body.message,
            evidence_ids=[{"doc_id": c["doc_id"], "chunk_id": c["chunk_id"]} for c in state.get("citations", [])],
            retrieved_sources=[{"title": c["title"], "url": c["source_url"]} for c in state.get("citations", [])],
            final_answer=answer,
            critique_notes=state.get("critique", ""),
        ))
        await db.commit()

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
