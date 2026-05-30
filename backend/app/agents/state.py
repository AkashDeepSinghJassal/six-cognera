"""Shared LangGraph state for the agent debate loop."""
from __future__ import annotations
from typing import Optional, Annotated
from typing_extensions import TypedDict
import operator


class AgentState(TypedDict):
    # Input
    user_question: str
    session_id: Optional[str]
    filters: dict                        # source, content_type, time_range, tags

    # Retrieval
    query_variants: list[str]            # rewritten queries from RetrievalSpecialist
    evidence_pack: list[dict]            # chunks with citations
    retrieval_iterations: int

    # Analysis
    analyst_draft: str
    critique: str                        # from RedTeam
    missing_evidence_queries: list[str]  # queries RedTeam requests
    needs_more_retrieval: bool

    # Final output
    final_answer: str
    citations: list[dict]                # [{doc_id, chunk_id, title, url, citation_hint}]
    debate_trail: list[dict]             # [{agent, content}] for UI transparency

    # Teaching mode
    mode: str                            # "chat" | "teach" | "quiz"
    quiz_output: Optional[dict]
