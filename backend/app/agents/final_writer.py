"""Final Writer: produces the grounded structured response and extracts citations."""
from __future__ import annotations
import structlog

from app.core.llm import chat_complete, build_system_message, build_user_message
from app.agents.state import AgentState

log = structlog.get_logger()

WRITER_SYSTEM = """\
You are a knowledge communication specialist. Write a clear, well-structured final answer
based on the analyst's findings and the red-team critique.

Structure your response EXACTLY as:

## Answer
[2-4 sentence direct answer to the question]

## Key Findings
[Bullet points of the most important facts, each citing evidence as [1], [2], etc.]

## Risks & Unknowns
[What is uncertain, missing, or contested - be honest]

## Recommended Next Steps
[1-3 actionable next steps, if applicable]

Rules:
- Every claim in Key Findings must cite an evidence number.
- Do NOT add information not present in the evidence.
- Keep it professional and concise.
"""


def _extract_citations(evidence_pack: list[dict]) -> list[dict]:
    return [
        {
            "index": i + 1,
            "doc_id": h.get("doc_id", ""),
            "chunk_id": h.get("chunk_id", ""),
            "title": h.get("title", "Unknown"),
            "source": h.get("source", ""),
            "source_url": h.get("source_url", ""),
            "citation_hint": h.get("citation_hint", ""),
            "score": round(h.get("rerank_score", h.get("rrf_score", 0)), 4),
        }
        for i, h in enumerate(evidence_pack)
    ]


async def final_writer_node(state: AgentState) -> dict:
    evidence = state.get("evidence_pack") or []
    evidence_summary = "\n".join(
        f"[{i+1}] {h.get('title', '?')} ({h.get('citation_hint', '')}): {h['chunk_text'][:400]}"
        for i, h in enumerate(evidence)
    )
    prompt = (
        f"User Question: {state['user_question']}\n\n"
        f"Analyst Findings:\n{state.get('analyst_draft', '')}\n\n"
        f"Red-Team Critique:\n{state.get('critique', 'No critique.')}\n\n"
        f"Evidence Chunks:\n{evidence_summary}"
    )

    final = await chat_complete([
        build_system_message(WRITER_SYSTEM),
        build_user_message(prompt),
    ])

    citations = _extract_citations(evidence)

    log.info("final_writer.done", answer_len=len(final), citations=len(citations))
    return {
        "final_answer": final,
        "citations": citations,
        "debate_trail": (state.get("debate_trail") or []) + [{"agent": "FinalWriter", "content": final}],
    }
