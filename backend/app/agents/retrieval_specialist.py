"""Retrieval Specialist: query rewriting + iterative hybrid retrieval."""
from __future__ import annotations
import json
import structlog

from app.core.llm import chat_complete, build_system_message, build_user_message
from app.retrieval.retriever import retrieve
from app.agents.state import AgentState

log = structlog.get_logger()

MAX_RETRIEVAL_ITERATIONS = 3

REWRITE_SYSTEM = """\
You are a search query expert. Given a user question, generate 3 alternative search queries
that would help retrieve the most relevant information from a corporate knowledge base.
Include synonyms, related terms, and entity variations.
Respond ONLY with a JSON array of strings: ["query1", "query2", "query3"]
"""


async def retrieval_specialist_node(state: AgentState) -> dict:
    question = state["user_question"]
    existing_queries = state.get("missing_evidence_queries") or []
    iterations = state.get("retrieval_iterations", 0)

    if iterations >= MAX_RETRIEVAL_ITERATIONS:
        log.warning("retrieval_specialist.max_iterations_reached")
        return {"retrieval_iterations": iterations}

    # If Red-Team provided targeted queries, use those; else rewrite original question
    if existing_queries and iterations > 0:
        queries = existing_queries
    else:
        try:
            raw = await chat_complete([
                build_system_message(REWRITE_SYSTEM),
                build_user_message(f"Question: {question}"),
            ])
            queries = json.loads(raw)
            if not isinstance(queries, list):
                queries = [question]
        except Exception:
            queries = [question]

    filters = state.get("filters", {})
    all_hits: list[dict] = []
    seen_ids: set[str] = {h["chunk_id"] for h in state.get("evidence_pack", [])}

    for q in queries[:3]:
        hits = await retrieve(q, n_candidates=15, top_k=5, filters=filters)
        for h in hits:
            if h["chunk_id"] not in seen_ids:
                all_hits.append(h)
                seen_ids.add(h["chunk_id"])

    combined = (state.get("evidence_pack") or []) + all_hits
    # Keep top 10 by rerank_score or rrf_score
    combined.sort(key=lambda h: h.get("rerank_score", h.get("rrf_score", 0)), reverse=True)
    combined = combined[:10]

    debate_entry = {
        "agent": "RetrievalSpecialist",
        "content": f"Retrieved {len(all_hits)} new chunks across {len(queries)} query variants. Total evidence: {len(combined)}.",
    }

    log.info("retrieval_specialist.done", new_hits=len(all_hits), total=len(combined))
    return {
        "query_variants": queries,
        "evidence_pack": combined,
        "retrieval_iterations": iterations + 1,
        "debate_trail": (state.get("debate_trail") or []) + [debate_entry],
    }
