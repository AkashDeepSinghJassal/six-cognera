"""Base connector contract - all connectors implement this interface."""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import AsyncIterator, Optional
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass
class RawPayload:
    source_id: str
    source_url: Optional[str]
    blob: bytes
    filename: str
    mime_type: str
    author: Optional[str] = None
    source_modified_at: Optional[datetime] = None
    tags: dict = field(default_factory=dict)
    is_deleted: bool = False


class BaseConnector(ABC):
    connector_type: str = "base"

    @abstractmethod
    async def fetch(self, since_cursor: Optional[str]) -> AsyncIterator[RawPayload]:
        """Yield raw payloads changed since cursor."""
        ...

    @abstractmethod
    async def get_deleted_ids(self, since_cursor: Optional[str]) -> list[str]:
        """Return source_ids that were deleted since cursor."""
        ...

    @abstractmethod
    def advance_cursor(self, payloads: list[RawPayload]) -> str:
        """Compute the new cursor value from the batch just processed."""
        ...

    async def sync(self, db: AsyncSession, scope: str) -> dict:
        """Full incremental sync: fetch ? ingest ? tombstone ? advance cursor."""
        from sqlalchemy import select
        from app.db.models import ConnectorCursor
        from app.pipeline.processor import ingest_blob, tombstone_document
        import uuid

        # Load cursor
        cursor_row = await db.scalar(
            select(ConnectorCursor).where(
                ConnectorCursor.connector_type == self.connector_type,
                ConnectorCursor.scope == scope,
            )
        )
        since = cursor_row.cursor_value if cursor_row else None
        run_id = str(uuid.uuid4())

        processed, errors = 0, 0
        payloads: list[RawPayload] = []

        try:
            async for payload in self.fetch(since):
                if payload.is_deleted:
                    doc_id = f"{self.connector_type}:{payload.source_id}"
                    await tombstone_document(db, doc_id)
                    continue
                result = await ingest_blob(
                    db=db,
                    blob=payload.blob,
                    filename=payload.filename,
                    mime_type=payload.mime_type,
                    source=self.connector_type,
                    source_id=payload.source_id,
                    source_url=payload.source_url,
                    source_modified_at=payload.source_modified_at,
                    connector_run_id=run_id,
                    author=payload.author,
                    tags=payload.tags,
                )
                if result.get("status") == "error":
                    errors += 1
                else:
                    processed += 1
                payloads.append(payload)

            new_cursor = self.advance_cursor(payloads) if payloads else since

            # Upsert cursor
            now = datetime.utcnow()
            if cursor_row:
                cursor_row.cursor_value = new_cursor
                cursor_row.last_sync_at = now
                cursor_row.last_sync_status = "ok"
                cursor_row.items_synced += processed
                cursor_row.last_error = None
            else:
                db.add(ConnectorCursor(
                    connector_type=self.connector_type,
                    scope=scope,
                    cursor_value=new_cursor,
                    last_sync_at=now,
                    last_sync_status="ok",
                    items_synced=processed,
                ))
            await db.commit()
            return {"status": "ok", "processed": processed, "errors": errors, "cursor": new_cursor}

        except Exception as exc:
            if cursor_row:
                cursor_row.last_sync_status = "error"
                cursor_row.last_error = str(exc)
                await db.commit()
            raise
