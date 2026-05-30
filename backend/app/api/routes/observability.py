"""Observability endpoint: connector health, tier counts, retrieval metrics."""
from __future__ import annotations
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db
from app.db.models import RawObject, Document, Chunk, IngestionEvent, ConnectorCursor, DecisionMemory

router = APIRouter(prefix="/observability", tags=["observability"])


@router.get("/providers")
async def get_provider_status():
    """Return configured LLM and embedding providers with availability."""
    from app.core.llm import list_available_providers
    from app.core.embeddings import get_embedding_model
    llm_providers = await list_available_providers()
    embedding_providers = await get_embedding_model().status()
    return {
        "llm_providers": llm_providers,
        "embedding_providers": embedding_providers,
        "active_embedding": get_embedding_model().active_provider,
    }


@router.get("")
async def get_metrics(db: AsyncSession = Depends(get_db)):
    # Tier counts
    raw_count = await db.scalar(select(func.count()).select_from(RawObject)) or 0
    doc_count = await db.scalar(select(func.count()).select_from(Document).where(Document.is_deleted == False)) or 0
    chunk_count = await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.is_indexed == True)) or 0
    decision_count = await db.scalar(select(func.count()).select_from(DecisionMemory)) or 0

    # Error count (last 24h)
    from datetime import datetime, timedelta
    yesterday = datetime.utcnow() - timedelta(hours=24)
    error_count = await db.scalar(
        select(func.count()).select_from(IngestionEvent)
        .where(IngestionEvent.event_type == "error", IngestionEvent.created_at >= yesterday)
    ) or 0

    # Connector health
    cursors = await db.scalars(select(ConnectorCursor))
    connector_health = [
        {
            "connector_type": c.connector_type,
            "scope": c.scope,
            "status": c.last_sync_status,
            "last_sync_at": c.last_sync_at,
            "items_synced": c.items_synced,
            "has_error": c.last_sync_status == "error",
        }
        for c in cursors
    ]

    # Content type breakdown
    ct_rows = await db.execute(
        select(Document.content_type, func.count().label("count"))
        .where(Document.is_deleted == False)
        .group_by(Document.content_type)
    )
    by_content_type = {row.content_type: row.count for row in ct_rows}

    # Recent ingestion events
    recent_events = await db.scalars(
        select(IngestionEvent).order_by(IngestionEvent.created_at.desc()).limit(10)
    )

    from app.core.llm import list_available_providers
    from app.core.embeddings import get_embedding_model
    llm_providers = await list_available_providers()

    return {
        "tiers": {
            "bronze_raw_objects": raw_count,
            "silver_documents": doc_count,
            "gold_indexed_chunks": chunk_count,
        },
        "decision_memory": {"total_decisions": decision_count},
        "errors_last_24h": error_count,
        "connector_health": connector_health,
        "by_content_type": by_content_type,
        "llm_providers": llm_providers,
        "active_embedding": get_embedding_model().active_provider,
        "recent_events": [
            {"event_type": e.event_type, "source": e.source, "message": e.message, "created_at": e.created_at}
            for e in recent_events
        ],
    }
