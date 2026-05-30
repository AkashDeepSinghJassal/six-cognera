"""File upload and ingestion endpoint."""
from __future__ import annotations
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.database import get_db
from app.db.models import IngestionEvent, Document, Chunk, RawObject
from app.pipeline.processor import ingest_blob

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/upload")
async def upload_files(
    files: list[UploadFile] = File(...),
    tags: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
):
    """Ingest one or more files through the Bronze?Silver?Gold pipeline."""
    tag_dict = {}
    if tags:
        import json
        try:
            tag_dict = json.loads(tags)
        except Exception:
            tag_dict = {"raw": tags}

    results = []
    batch_id = str(uuid.uuid4())

    for file in files:
        blob = await file.read()
        mime = file.content_type or "application/octet-stream"
        filename = file.filename or "upload"
        import hashlib
        source_id = hashlib.sha256(blob).hexdigest()[:32] + "_" + filename

        result = await ingest_blob(
            db=db,
            blob=blob,
            filename=filename,
            mime_type=mime,
            source="upload",
            source_id=source_id,
            batch_id=batch_id,
            tags=tag_dict,
        )
        results.append({"filename": filename, **result})

    return {"batch_id": batch_id, "results": results}


@router.get("/events")
async def get_ingestion_events(
    limit: int = 50,
    source: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(IngestionEvent).order_by(IngestionEvent.created_at.desc()).limit(limit)
    if source:
        query = query.where(IngestionEvent.source == source)
    rows = await db.scalars(query)
    return [
        {"id": e.id, "event_type": e.event_type, "source": e.source, "doc_id": e.doc_id, "message": e.message, "created_at": e.created_at}
        for e in rows
    ]
