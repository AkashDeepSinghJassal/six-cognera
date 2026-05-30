"""Decision Memory API: browse past Q&A decisions."""
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import DecisionMemory

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("")
async def list_decisions(
    session_id: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    query = select(DecisionMemory).order_by(DecisionMemory.created_at.desc()).limit(limit).offset(offset)
    if session_id:
        query = query.where(DecisionMemory.session_id == session_id)
    rows = await db.scalars(query)
    return [
        {
            "id": m.id,
            "session_id": m.session_id,
            "user_question": m.user_question,
            "final_answer": m.final_answer[:300],
            "retrieved_sources": m.retrieved_sources,
            "critique_notes": m.critique_notes,
            "created_at": m.created_at,
        }
        for m in rows
    ]


@router.get("/{memory_id}")
async def get_decision(memory_id: str, db: AsyncSession = Depends(get_db)):
    m = await db.get(DecisionMemory, memory_id)
    if not m:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Decision not found")
    return {
        "id": m.id,
        "session_id": m.session_id,
        "user_question": m.user_question,
        "final_answer": m.final_answer,
        "evidence_ids": m.evidence_ids,
        "retrieved_sources": m.retrieved_sources,
        "critique_notes": m.critique_notes,
        "outcome_notes": m.outcome_notes,
        "created_at": m.created_at,
    }


@router.patch("/{memory_id}/outcome")
async def update_outcome(memory_id: str, outcome_notes: str, db: AsyncSession = Depends(get_db)):
    m = await db.get(DecisionMemory, memory_id)
    if not m:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Decision not found")
    m.outcome_notes = outcome_notes
    await db.commit()
    return {"status": "updated"}
