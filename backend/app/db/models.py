"""SQLAlchemy ORM models for all three tiers and supporting tables."""
from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    String, Text, Integer, Float, Boolean, DateTime,
    ForeignKey, JSON, Index, Enum as SAEnum
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
import enum


class Base(DeclarativeBase):
    pass


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.utcnow()


# ---------------------------------------------------------------------------
# BRONZE - Raw, immutable objects
# ---------------------------------------------------------------------------

class RawObject(Base):
    __tablename__ = "raw_objects"

    raw_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    source: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String(512), nullable=False)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False, default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256
    blob_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    source_modified_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    connector_run_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    batch_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    extra_meta: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        Index("ix_raw_source_source_id", "source", "source_id", unique=True),
    )


# ---------------------------------------------------------------------------
# SILVER - Normalized documents
# ---------------------------------------------------------------------------

class ContentType(str, enum.Enum):
    pdf = "pdf"
    spreadsheet = "spreadsheet"
    chat_thread = "chat_thread"
    ticket = "ticket"
    confluence_page = "confluence_page"
    transcript = "transcript"
    web_page = "web_page"
    unknown = "unknown"


class Document(Base):
    __tablename__ = "documents"

    doc_id: Mapped[str] = mapped_column(String(512), primary_key=True)  # source:source_id
    title: Mapped[str] = mapped_column(Text, nullable=False, default="Untitled")
    body_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    source: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False, default=ContentType.unknown)
    author: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    indexed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processing_version: Mapped[int] = mapped_column(Integer, default=1)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    tags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)       # {project, team, product, ...}
    raw_refs: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)   # [raw_id, ...]
    structured_artifacts: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Excel table JSON

    chunks: Mapped[list["Chunk"]] = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_doc_source_type", "source", "content_type"),
    )


# ---------------------------------------------------------------------------
# GOLD - Chunks (retrieval units)
# ---------------------------------------------------------------------------

class Chunk(Base):
    __tablename__ = "chunks"

    chunk_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    doc_id: Mapped[str] = mapped_column(String(512), ForeignKey("documents.doc_id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    section: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    turn_markers: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    time_hint: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    token_count: Mapped[int] = mapped_column(Integer, default=0)
    processing_version: Mapped[int] = mapped_column(Integer, default=1)
    is_indexed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    document: Mapped["Document"] = relationship("Document", back_populates="chunks")

    __table_args__ = (
        Index("ix_chunk_doc_idx", "doc_id", "chunk_index"),
    )


# ---------------------------------------------------------------------------
# Decision Memory
# ---------------------------------------------------------------------------

class DecisionMemory(Base):
    __tablename__ = "decision_memory"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    user_question: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)     # [{doc_id, chunk_id}]
    retrieved_sources: Mapped[Optional[list]] = mapped_column(JSON, nullable=True) # [{title, url}]
    final_answer: Mapped[str] = mapped_column(Text, nullable=False)
    critique_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    outcome_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# Connector cursors (checkpoints for incremental sync)
# ---------------------------------------------------------------------------

class ConnectorCursor(Base):
    __tablename__ = "connector_cursors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    connector_type: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(256), nullable=False)  # project key / space / channel
    cursor_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    last_sync_status: Mapped[str] = mapped_column(String(32), default="never")
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    items_synced: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index("ix_cursor_type_scope", "connector_type", "scope", unique=True),
    )


# ---------------------------------------------------------------------------
# Ingestion events (audit log)
# ---------------------------------------------------------------------------

class IngestionEvent(Base):
    __tablename__ = "ingestion_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)  # ingest/normalize/chunk/index/error
    source: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    doc_id: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    raw_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


# ---------------------------------------------------------------------------
# Chat sessions + messages
# ---------------------------------------------------------------------------

class ChatSession(Base):
    __tablename__ = "chat_sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    messages: Mapped[list["ChatMessage"]] = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan", order_by="ChatMessage.created_at")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("chat_sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[str] = mapped_column(String(16), nullable=False)   # user / assistant / system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")
