"""Hybrid retriever: BM25 + Vector merged via Reciprocal Rank Fusion (RRF), then reranked."""
from __future__ import annotations
from typing import Optional
import structlog

from app.retrieval.vector_store import get_vector_store
from app.retrieval.bm25_store import get_bm25_store
from app.retrieval.reranker import get_reranker

log = structlog.get_logger()

RRF_K = 60  # standard RRF constant


def _rrf_merge(keyword_hits: list[dict], vector_hits: list[dict]) -> list[dict]:
    """Merge two ranked lists via Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    hit_map: dict[str, dict] = {}

    for rank, hit in enumerate(keyword_hits):
        cid = hit["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
        hit_map[cid] = hit

    for rank, hit in enumerate(vector_hits):
        cid = hit["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
        if cid not in hit_map:
            hit_map[cid] = hit
        else:
            hit_map[cid]["retrieval_mode"] = "hybrid"

    ranked = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
    merged = []
    for cid in ranked:
        h = hit_map[cid].copy()
        h["rrf_score"] = scores[cid]
        merged.append(h)
    return merged


def _build_chroma_where(filters: dict) -> Optional[dict]:
    """Build ChromaDB $and/$eq filter from flat filter dict."""
    conditions = []
    if filters.get("source"):
        conditions.append({"source": {"$eq": filters["source"]}})
    if filters.get("content_type"):
        conditions.append({"content_type": {"$eq": filters["content_type"]}})
    if not conditions:
        return None
    return {"$and": conditions} if len(conditions) > 1 else conditions[0]


async def retrieve(
    query: str,
    *,
    n_candidates: int = 20,
    top_k: int = 6,
    filters: Optional[dict] = None,
    skip_rerank: bool = False,
) -> list[dict]:
    """
    Returns an evidence pack: list of dicts with chunk_text, doc_id, title,
    source, source_url, page_number, section, score, retrieval_mode,
    citation_hint.
    """
    filters = filters or {}
    vs = get_vector_store()
    bm25 = get_bm25_store()

    chroma_where = _build_chroma_where(filters)
    vector_hits = await vs.query_async(query, n_results=n_candidates, where=chroma_where)
    keyword_hits = bm25.query(query, n_results=n_candidates)

    merged = _rrf_merge(keyword_hits, vector_hits)

    if not skip_rerank and merged:
        reranker = get_reranker()
        merged = await reranker.rerank_async(query, merged, top_k=top_k)
    else:
        merged = merged[:top_k]

    # Enrich with citation_hint
    for hit in merged:
        parts = []
        if hit.get("page_number"):
            parts.append(f"p.{hit['page_number']}")
        if hit.get("section"):
            parts.append(hit["section"][:60])
        if hit.get("turn_markers"):
            parts.append(hit["turn_markers"])
        hit["citation_hint"] = " | ".join(parts) if parts else ""

    log.info("retriever.results", query=query[:60], hits=len(merged))
    return merged
