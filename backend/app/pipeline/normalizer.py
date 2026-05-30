"""Normalize a RawObject into a Silver Document."""
from __future__ import annotations
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
import structlog

from app.db.models import Document, ContentType

log = structlog.get_logger()


def _detect_content_type(mime_type: str, filename: str) -> str:
    mime = mime_type.lower()
    fname = filename.lower()
    if "pdf" in mime or fname.endswith(".pdf"):
        return ContentType.pdf
    if "spreadsheet" in mime or "excel" in mime or fname.endswith((".xlsx", ".xls", ".csv")):
        return ContentType.spreadsheet
    if "wordprocessing" in mime or fname.endswith((".docx", ".doc")):
        return ContentType.transcript
    if "text" in mime and ("chat" in fname or "thread" in fname):
        return ContentType.chat_thread
    if fname.endswith(".docx") and ("transcript" in fname or "meeting" in fname):
        return ContentType.transcript
    return ContentType.unknown


def _extract_title(pages: list[dict[str, Any]], filename: str) -> str:
    """Best-effort title: first heading from first page, or filename."""
    if pages:
        first_lines = [l.strip() for l in pages[0]["text"].split("\n") if l.strip()]
        if first_lines and len(first_lines[0]) < 200:
            return first_lines[0]
    return Path(filename).stem.replace("_", " ").replace("-", " ").title()


def build_document(
    *,
    raw_id: str,
    source: str,
    source_id: str,
    source_url: Optional[str],
    mime_type: str,
    filename: str,
    pages: list[dict[str, Any]],
    author: Optional[str] = None,
    created_at: Optional[datetime] = None,
    updated_at: Optional[datetime] = None,
    tags: Optional[dict] = None,
    extra_meta: Optional[dict] = None,
) -> Document:
    """Construct a Silver Document from loaded pages."""
    doc_id = f"{source}:{source_id}"
    content_type = _detect_content_type(mime_type, filename)
    full_text = "\n\n".join(p["text"] for p in pages)
    title = _extract_title(pages, filename)

    # Collect structured artifacts from Excel sheets
    structured_artifacts: dict = {}
    for p in pages:
        if p.get("sheet") and p.get("extra", {}).get("table"):
            structured_artifacts[p["sheet"]] = p["extra"]["table"]

    log.info("normalizer.document", doc_id=doc_id, content_type=content_type, title=title[:60])

    return Document(
        doc_id=doc_id,
        title=title,
        body_text=full_text,
        source=source,
        source_url=source_url,
        content_type=content_type,
        author=author,
        created_at=created_at,
        updated_at=updated_at or datetime.utcnow(),
        raw_refs=[raw_id],
        tags=tags or {},
        structured_artifacts=structured_artifacts if structured_artifacts else None,
        processing_version=1,
    )
