"""Knowledge explorer: browse Bronze/Silver/Gold tiers and semantic search."""
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db
from app.db.models import RawObject, Document, Chunk
from app.retrieval.retriever import retrieve

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/search")
async def semantic_search(
    q: str,
    source: Optional[str] = None,
    content_type: Optional[str] = None,
    top_k: int = Query(8, ge=1, le=20),
):
    """Semantic + keyword hybrid search across the knowledge base."""
    filters = {}
    if source:
        filters["source"] = source
    if content_type:
        filters["content_type"] = content_type
    hits = await retrieve(q, top_k=top_k, filters=filters)
    return {"query": q, "results": hits}


@router.get("/documents")
async def list_documents(
    source: Optional[str] = None,
    content_type: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List Silver-layer documents with pagination and filters."""
    query = select(Document).where(Document.is_deleted == False).order_by(Document.updated_at.desc()).limit(limit).offset(offset)
    if source:
        query = query.where(Document.source == source)
    if content_type:
        query = query.where(Document.content_type == content_type)
    rows = await db.scalars(query)
    docs = list(rows)

    # Chunk counts
    total_query = select(func.count()).select_from(Document).where(Document.is_deleted == False)
    total = await db.scalar(total_query) or 0

    return {
        "total": total,
        "documents": [
            {
                "doc_id": d.doc_id,
                "title": d.title,
                "source": d.source,
                "source_url": d.source_url,
                "content_type": d.content_type,
                "author": d.author,
                "updated_at": d.updated_at,
                "tags": d.tags,
                "processing_version": d.processing_version,
            }
            for d in docs
        ],
    }


@router.get("/documents/{doc_id}")
async def get_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    doc = await db.get(Document, doc_id)
    if not doc or doc.is_deleted:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Document not found")
    chunks = await db.scalars(select(Chunk).where(Chunk.doc_id == doc_id).order_by(Chunk.chunk_index))
    return {
        "doc_id": doc.doc_id,
        "title": doc.title,
        "source": doc.source,
        "source_url": doc.source_url,
        "content_type": doc.content_type,
        "body_text": doc.body_text[:5000],
        "author": doc.author,
        "updated_at": doc.updated_at,
        "tags": doc.tags,
        "structured_artifacts": doc.structured_artifacts,
        "raw_refs": doc.raw_refs,
        "chunks": [
            {"chunk_id": c.chunk_id, "chunk_index": c.chunk_index, "chunk_text": c.chunk_text[:300], "section": c.section, "page_number": c.page_number}
            for c in chunks
        ],
    }


@router.get("/stats")
async def tier_stats(db: AsyncSession = Depends(get_db)):
    """Bronze/Silver/Gold counts and source breakdown."""
    raw_count = await db.scalar(select(func.count()).select_from(RawObject)) or 0
    doc_count = await db.scalar(select(func.count()).select_from(Document).where(Document.is_deleted == False)) or 0
    chunk_count = await db.scalar(select(func.count()).select_from(Chunk).where(Chunk.is_indexed == True)) or 0

    # Source breakdown
    source_rows = await db.execute(
        select(Document.source, func.count().label("count"))
        .where(Document.is_deleted == False)
        .group_by(Document.source)
    )
    sources = {row.source: row.count for row in source_rows}

    return {
        "bronze": {"raw_objects": raw_count},
        "silver": {"documents": doc_count},
        "gold": {"indexed_chunks": chunk_count},
        "by_source": sources,
    }
