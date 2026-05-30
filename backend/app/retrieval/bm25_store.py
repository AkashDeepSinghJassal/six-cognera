"""BM25 keyword index backed by rank-bm25.

Rebuilt in memory on startup from SQLite, then updated incrementally.
"""
from __future__ import annotations
import re
from functools import lru_cache
from typing import TYPE_CHECKING
import structlog
from rank_bm25 import BM25Okapi

if TYPE_CHECKING:
    from app.db.models import Chunk, Document

log = structlog.get_logger()


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())


class BM25Store:
    def __init__(self) -> None:
        self._chunk_ids: list[str] = []
        self._chunk_texts: list[str] = []
        self._chunk_metas: list[dict] = []
        self._bm25: BM25Okapi | None = None

    def _rebuild(self) -> None:
        if not self._chunk_texts:
            self._bm25 = None
            return
        tokenized = [_tokenize(t) for t in self._chunk_texts]
        self._bm25 = BM25Okapi(tokenized)

    def add_chunks(self, chunks: list["Chunk"], doc: "Document") -> None:
        for chunk in chunks:
            self._chunk_ids.append(chunk.chunk_id)
            self._chunk_texts.append(chunk.chunk_text)
            self._chunk_metas.append({
                "doc_id": doc.doc_id,
                "title": doc.title,
                "source": doc.source,
                "source_url": doc.source_url or "",
                "content_type": doc.content_type,
                "section": chunk.section or "",
                "page_number": chunk.page_number or 0,
                "turn_markers": chunk.turn_markers or "",
                "updated_at": doc.updated_at.isoformat() if doc.updated_at else "",
                "tags": str(doc.tags or {}),
            })
        self._rebuild()

    def remove_chunks(self, chunk_ids: list[str]) -> None:
        ids_set = set(chunk_ids)
        new_ids, new_texts, new_metas = [], [], []
        for cid, ct, cm in zip(self._chunk_ids, self._chunk_texts, self._chunk_metas):
            if cid not in ids_set:
                new_ids.append(cid)
                new_texts.append(ct)
                new_metas.append(cm)
        self._chunk_ids = new_ids
        self._chunk_texts = new_texts
        self._chunk_metas = new_metas
        self._rebuild()

    def query(self, query_text: str, n_results: int = 10) -> list[dict]:
        if self._bm25 is None or not self._chunk_ids:
            return []
        tokens = _tokenize(query_text)
        scores = self._bm25.get_scores(tokens)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:n_results]
        hits = []
        for idx in top_indices:
            if scores[idx] <= 0:
                continue
            hits.append({
                "chunk_id": self._chunk_ids[idx],
                "chunk_text": self._chunk_texts[idx],
                "score": float(scores[idx]),
                "retrieval_mode": "keyword",
                **self._chunk_metas[idx],
            })
        return hits

    async def bootstrap_from_db(self, db) -> None:
        """Load all indexed chunks from SQLite on startup."""
        from sqlalchemy import select
        from app.db.models import Chunk, Document
        result = await db.execute(
            select(Chunk, Document)
            .join(Document, Chunk.doc_id == Document.doc_id)
            .where(Chunk.is_indexed == True, Document.is_deleted == False)
        )
        rows = result.all()
        for chunk, doc in rows:
            self._chunk_ids.append(chunk.chunk_id)
            self._chunk_texts.append(chunk.chunk_text)
            self._chunk_metas.append({
                "doc_id": doc.doc_id,
                "title": doc.title,
                "source": doc.source,
                "source_url": doc.source_url or "",
                "content_type": doc.content_type,
                "section": chunk.section or "",
                "page_number": chunk.page_number or 0,
                "turn_markers": chunk.turn_markers or "",
                "updated_at": doc.updated_at.isoformat() if doc.updated_at else "",
                "tags": str(doc.tags or {}),
            })
        self._rebuild()
        log.info("bm25.bootstrapped", chunks=len(self._chunk_ids))


@lru_cache
def get_bm25_store() -> BM25Store:
    return BM25Store()
