"""Cross-encoder reranker using sentence-transformers ms-marco-MiniLM."""
from __future__ import annotations
import asyncio
from functools import lru_cache
import structlog

log = structlog.get_logger()

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class Reranker:
    def __init__(self) -> None:
        self._model = None

    def _ensure_model(self) -> None:
        if self._model is None:
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(RERANKER_MODEL)
            log.info("reranker.loaded", model=RERANKER_MODEL)

    def rerank(self, query: str, hits: list[dict], top_k: int = 6) -> list[dict]:
        if not hits:
            return []
        self._ensure_model()
        pairs = [(query, h["chunk_text"]) for h in hits]
        scores = self._model.predict(pairs)  # type: ignore[union-attr]
        for hit, score in zip(hits, scores):
            hit["rerank_score"] = float(score)
        reranked = sorted(hits, key=lambda h: h.get("rerank_score", 0), reverse=True)
        return reranked[:top_k]

    async def rerank_async(self, query: str, hits: list[dict], top_k: int = 6) -> list[dict]:
        return await asyncio.get_event_loop().run_in_executor(
            None, self.rerank, query, hits, top_k
        )


@lru_cache
def get_reranker() -> Reranker:
    return Reranker()
