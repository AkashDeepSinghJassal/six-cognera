"""Orchestrates the full Bronze ? Silver ? Gold pipeline.

Idempotent: re-running with same content (same checksum) is a no-op.
Bumping processing_version triggers re-chunking / re-indexing.
"""
from __future__ import annotations
import hashlib
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
import aiofiles
import structlog
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import RawObject, Document, Chunk, IngestionEvent
from app.pipeline.loaders import load_blob
from app.pipeline.normalizer import build_document
from app.pipeline.chunker import chunk_pages
from app.retrieval.vector_store import get_vector_store
from app.retrieval.bm25_store import get_bm25_store

log = structlog.get_logger()
settings = get_settings()


def _sha256(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


async def _log_event(db: AsyncSession, event_type: str, source: str, doc_id: Optional[str] = None, raw_id: Optional[str] = None, message: Optional[str] = None) -> None:
    db.add(IngestionEvent(event_type=event_type, source=source, doc_id=doc_id, raw_id=raw_id, message=message))
    await db.flush()


async def ingest_blob(
    *,
    db: AsyncSession,
    blob: bytes,
    filename: str,
    mime_type: str,
    source: str,
    source_id: str,
    source_url: Optional[str] = None,
    source_modified_at: Optional[datetime] = None,
    connector_run_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    author: Optional[str] = None,
    tags: Optional[dict] = None,
) -> dict:
    """Full pipeline: Bronze ? Silver ? Gold. Returns status dict."""
    checksum = _sha256(blob)

    # --- BRONZE: idempotency check ---
    existing_raw = await db.scalar(
        select(RawObject).where(
            RawObject.source == source,
            RawObject.source_id == source_id,
        )
    )
    if existing_raw and existing_raw.checksum == checksum:
        log.info("processor.skip_unchanged", source=source, source_id=source_id)
        return {"status": "skipped", "reason": "unchanged", "doc_id": f"{source}:{source_id}"}

    # Store blob to disk
    blob_dir = Path(settings.blob_dir)
    blob_dir.mkdir(parents=True, exist_ok=True)
    raw_id = existing_raw.raw_id if existing_raw else str(uuid.uuid4())
    blob_path = str(blob_dir / f"{raw_id}_{filename}")
    async with aiofiles.open(blob_path, "wb") as f:
        await f.write(blob)

    # Upsert RawObject
    if existing_raw:
        existing_raw.checksum = checksum
        existing_raw.blob_path = blob_path
        existing_raw.source_modified_at = source_modified_at
        existing_raw.ingested_at = datetime.utcnow()
        existing_raw.connector_run_id = connector_run_id
        raw_obj = existing_raw
    else:
        raw_obj = RawObject(
            raw_id=raw_id,
            source=source,
            source_id=source_id,
            source_url=source_url,
            mime_type=mime_type,
            size_bytes=len(blob),
            checksum=checksum,
            blob_path=blob_path,
            source_modified_at=source_modified_at,
            connector_run_id=connector_run_id,
            batch_id=batch_id,
        )
        db.add(raw_obj)

    await db.flush()
    await _log_event(db, "ingest", source, raw_id=raw_obj.raw_id)

    # --- SILVER: normalize ---
    try:
        pages = load_blob(blob, mime_type, filename)
    except Exception as exc:
        await _log_event(db, "error", source, raw_id=raw_obj.raw_id, message=f"load_blob failed: {exc}")
        await db.commit()
        return {"status": "error", "reason": str(exc)}

    doc = build_document(
        raw_id=raw_obj.raw_id,
        source=source,
        source_id=source_id,
        source_url=source_url,
        mime_type=mime_type,
        filename=filename,
        pages=pages,
        author=author,
        tags=tags,
    )

    existing_doc = await db.get(Document, doc.doc_id)
    if existing_doc:
        existing_doc.title = doc.title
        existing_doc.body_text = doc.body_text
        existing_doc.content_type = doc.content_type
        existing_doc.updated_at = datetime.utcnow()
        existing_doc.processing_version += 1
        existing_doc.structured_artifacts = doc.structured_artifacts
        existing_doc.raw_refs = list(set((existing_doc.raw_refs or []) + [raw_obj.raw_id]))
        # Remove old chunks from indexes
        old_chunks = await db.scalars(select(Chunk).where(Chunk.doc_id == doc.doc_id))
        vs = get_vector_store()
        bm25 = get_bm25_store()
        old_chunk_ids = [c.chunk_id for c in old_chunks]
        if old_chunk_ids:
            vs.delete_chunks(old_chunk_ids)
            bm25.remove_chunks(old_chunk_ids)
        await db.execute(
            Chunk.__table__.delete().where(Chunk.doc_id == doc.doc_id)
        )
        silver_doc = existing_doc
    else:
        db.add(doc)
        silver_doc = doc

    await db.flush()
    await _log_event(db, "normalize", source, doc_id=silver_doc.doc_id)

    # --- GOLD: chunk + index ---
    raw_chunks = chunk_pages(pages, silver_doc.content_type)
    chunk_objs = []
    for rc in raw_chunks:
        c = Chunk(
            chunk_id=str(uuid.uuid4()),
            doc_id=silver_doc.doc_id,
            chunk_index=rc["chunk_index"],
            chunk_text=rc["chunk_text"],
            section=rc.get("section"),
            page_number=rc.get("page_number"),
            turn_markers=rc.get("turn_markers"),
            time_hint=rc.get("time_hint"),
            token_count=rc.get("token_count", 0),
            is_indexed=False,
        )
        chunk_objs.append(c)
        db.add(c)

    await db.flush()

    # Index into ChromaDB + BM25
    vs = get_vector_store()
    bm25 = get_bm25_store()
    await vs.add_chunks_async(chunk_objs, silver_doc)
    bm25.add_chunks(chunk_objs, silver_doc)

    # Mark as indexed
    for c in chunk_objs:
        c.is_indexed = True

    await db.commit()
    await _log_event(db, "index", source, doc_id=silver_doc.doc_id, message=f"{len(chunk_objs)} chunks")
    await db.commit()

    log.info("processor.done", doc_id=silver_doc.doc_id, chunks=len(chunk_objs))
    return {"status": "ok", "doc_id": silver_doc.doc_id, "chunks": len(chunk_objs)}


async def tombstone_document(db: AsyncSession, doc_id: str) -> None:
    """Mark a document deleted and remove its chunks from indexes."""
    doc = await db.get(Document, doc_id)
    if not doc:
        return
    doc.is_deleted = True
    chunks = list(await db.scalars(select(Chunk).where(Chunk.doc_id == doc_id)))
    chunk_ids = [c.chunk_id for c in chunks]
    vs = get_vector_store()
    bm25 = get_bm25_store()
    vs.delete_chunks(chunk_ids)
    bm25.remove_chunks(chunk_ids)
    await db.commit()
    log.info("processor.tombstoned", doc_id=doc_id, chunks=len(chunk_ids))
