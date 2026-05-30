"""Seed the SIX data pack into the knowledge base on first startup."""
from __future__ import annotations
from pathlib import Path
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.db.models import Document
from app.pipeline.processor import ingest_blob

log = structlog.get_logger()

DATA_DIR = Path(__file__).parent.parent.parent / "SIX_Hack_Zurich-main"

MIME_MAP = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".txt": "text/plain",
}


async def seed_data_pack(db: AsyncSession) -> None:
    # Skip if already seeded
    existing = await db.scalar(
        select(func.count()).select_from(Document).where(Document.source == "upload")
    )
    if existing and existing > 0:
        log.info("seed.already_done", documents=existing)
        return

    if not DATA_DIR.exists():
        log.warning("seed.data_dir_missing", path=str(DATA_DIR))
        return

    files = list(DATA_DIR.iterdir())
    log.info("seed.starting", files=len(files), path=str(DATA_DIR))

    for fp in files:
        if fp.suffix.lower() not in MIME_MAP:
            continue
        try:
            blob = fp.read_bytes()
            mime = MIME_MAP[fp.suffix.lower()]
            result = await ingest_blob(
                db=db,
                blob=blob,
                filename=fp.name,
                mime_type=mime,
                source="upload",
                source_id=f"seed_{fp.stem}",
                tags={"origin": "six_data_pack"},
            )
            log.info("seed.file", filename=fp.name, status=result.get("status"), chunks=result.get("chunks", 0))
        except Exception as exc:
            log.error("seed.error", filename=fp.name, error=str(exc))

    log.info("seed.complete")
