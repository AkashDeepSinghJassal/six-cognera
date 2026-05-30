"""ChromaDB vector store wrapper."""
from __future__ import annotations
import asyncio
from functools import lru_cache
from typing import Optional, TYPE_CHECKING
import structlog
import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_settings
from app.core.embeddings import get_embedding_model

if TYPE_CHECKING:
    from app.db.models import Chunk, Document

log = structlog.get_logger()
settings = get_settings()

COLLECTION_NAME = "company_brain"


class VectorStore:
    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        log.info("vector_store.ready", collection=COLLECTION_NAME)

    def delete_chunks(self, chunk_ids: list[str]) -> None:
        if not chunk_ids:
            return
        self._collection.delete(ids=chunk_ids)

    async def add_chunks_async(self, chunks: list["Chunk"], doc: "Document") -> None:
        if not chunks:
            return
        embedder = get_embedding_model()
        texts = [c.chunk_text for c in chunks]
        embeddings = await embedder.embed(texts)

        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=embeddings,
            documents=texts,
            metadatas=[
                {
                    "doc_id": doc.doc_id,
                    "title": doc.title[:256],
                    "source": doc.source,
                    "source_url": doc.source_url or "",
                    "content_type": doc.content_type,
                    "section": c.section or "",
                    "page_number": c.page_number or 0,
                    "turn_markers": c.turn_markers or "",
                    "updated_at": doc.updated_at.isoformat() if doc.updated_at else "",
                    "tags": str(doc.tags or {}),
                }
                for c in chunks
            ],
        )
        log.info("vector_store.upserted", doc_id=doc.doc_id, count=len(chunks))

    async def query_async(
        self,
        query_text: str,
        n_results: int = 10,
        where: Optional[dict] = None,
    ) -> list[dict]:
        embedder = get_embedding_model()
        query_embedding = await embedder.embed_one(query_text)
        kwargs: dict = {"query_embeddings": [query_embedding], "n_results": n_results, "include": ["documents", "metadatas", "distances"]}
        if where:
            kwargs["where"] = where
        results = self._collection.query(**kwargs)

        hits = []
        if results["ids"] and results["ids"][0]:
            for chunk_id, text, meta, dist in zip(
                results["ids"][0],
                results["documents"][0],  # type: ignore[index]
                results["metadatas"][0],  # type: ignore[index]
                results["distances"][0],  # type: ignore[index]
            ):
                hits.append({
                    "chunk_id": chunk_id,
                    "chunk_text": text,
                    "score": float(1 - dist),
                    "retrieval_mode": "vector",
                    **meta,
                })
        return hits


@lru_cache
def get_vector_store() -> VectorStore:
    return VectorStore()
