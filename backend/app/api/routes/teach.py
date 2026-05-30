"""Teaching mode endpoint: quizzes, flashcards, summaries."""
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.agents.orchestrator import run_agent

router = APIRouter(prefix="/teach", tags=["teach"])


class TeachRequest(BaseModel):
    topic: str
    doc_id: Optional[str] = None
    source: Optional[str] = None
    content_type: Optional[str] = None


@router.post("/generate")
async def generate_teaching_materials(body: TeachRequest, db: AsyncSession = Depends(get_db)):
    """Generate quiz, flashcards, and summary for a topic or specific document."""
    filters: dict = {}
    if body.source:
        filters["source"] = body.source
    if body.content_type:
        filters["content_type"] = body.content_type

    question = f"Explain and teach me about: {body.topic}"
    if body.doc_id:
        question = f"Create learning materials from document {body.doc_id}: {body.topic}"

    state = await run_agent(question, filters=filters)

    return {
        "topic": body.topic,
        "summary": state.get("final_answer", ""),
        "quiz": state.get("quiz_output", {}).get("quiz", []),
        "flashcards": state.get("quiz_output", {}).get("flashcards", []),
        "citations": state.get("citations", []),
    }
