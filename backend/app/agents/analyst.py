"""Analyst: synthesizes evidence pack into findings and a draft recommendation."""
from __future__ import annotations
import structlog

from app.core.llm import chat_complete, build_system_message, build_user_message
from app.agents.state import AgentState

log = structlog.get_logger()

ANALYST_SYSTEM = """\
You are a senior knowledge analyst at a financial services company.
Given a user question and a set of evidence chunks retrieved from the company knowledge base,
synthesize the evidence into clear findings. 

Rules:
- Ground every claim in the provided evidence. If evidence is insufficient, say so explicitly.
- Identify contradictions or gaps in the evidence.
- Draft a concise recommendation or answer.
- Mark any claim without evidence as [assumption] or [unknown].
- Do NOT invent facts.
"""


def _format_evidence(evidence_pack: list[dict]) -> str:
    parts = []
    for i, hit in enumerate(evidence_pack, 1):
        citation = hit.get("citation_hint") or f"p.{hit.get('page_number', '?')}"
        parts.append(
            f"[{i}] Source: {hit.get('title', 'Unknown')} ({hit.get('source', '')}) {citation}\n"
            f"{hit['chunk_text'][:600]}"
        )
    return "\n\n---\n\n".join(parts)


async def analyst_node(state: AgentState) -> dict:
    evidence = state.get("evidence_pack") or []
    if not evidence:
        draft = "No relevant evidence was found in the knowledge base for this question."
        return {
            "analyst_draft": draft,
            "debate_trail": (state.get("debate_trail") or []) + [{"agent": "Analyst", "content": draft}],
        }

    evidence_text = _format_evidence(evidence)
    prompt = f"User Question: {state['user_question']}\n\nEvidence:\n{evidence_text}"

    draft = await chat_complete([
        build_system_message(ANALYST_SYSTEM),
        build_user_message(prompt),
    ])

    log.info("analyst.done", draft_len=len(draft))
    return {
        "analyst_draft": draft,
        "debate_trail": (state.get("debate_trail") or []) + [{"agent": "Analyst", "content": draft}],
    }
