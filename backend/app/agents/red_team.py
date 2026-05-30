"""Red-Team Critic: challenges the analyst draft and identifies missing evidence."""
from __future__ import annotations
import json
import structlog

from app.core.llm import chat_complete, build_system_message, build_user_message
from app.agents.state import AgentState

log = structlog.get_logger()

RED_TEAM_SYSTEM = """\
You are a critical reviewer at a financial services company.
Your job is to rigorously evaluate the analyst's draft answer.

For each major claim, check:
1. Is it directly supported by the provided evidence chunks?
2. Is there counter-evidence or alternative interpretations?
3. What important information is missing?

Respond with a JSON object:
{
  "critique": "your detailed critique here",
  "needs_more_retrieval": true|false,
  "missing_evidence_queries": ["query1", "query2"]  // max 3, only if needs_more_retrieval is true
}

If the draft is well-supported, set needs_more_retrieval to false and missing_evidence_queries to [].
"""


async def red_team_node(state: AgentState) -> dict:
    evidence = state.get("evidence_pack") or []
    evidence_summary = "\n".join(
        f"[{i+1}] {h.get('title', '?')} - {h['chunk_text'][:200]}"
        for i, h in enumerate(evidence)
    )
    prompt = (
        f"User Question: {state['user_question']}\n\n"
        f"Analyst Draft:\n{state.get('analyst_draft', '')}\n\n"
        f"Available Evidence:\n{evidence_summary}"
    )

    raw = await chat_complete([
        build_system_message(RED_TEAM_SYSTEM),
        build_user_message(prompt),
    ])

    try:
        parsed = json.loads(raw)
        critique = parsed.get("critique", raw)
        needs_more = bool(parsed.get("needs_more_retrieval", False))
        missing_queries = parsed.get("missing_evidence_queries", [])[:3]
    except (json.JSONDecodeError, AttributeError):
        critique = raw
        needs_more = False
        missing_queries = []

    # Don't loop more than MAX_RETRIEVAL_ITERATIONS total
    if state.get("retrieval_iterations", 0) >= 3:
        needs_more = False
        missing_queries = []

    log.info("red_team.done", needs_more=needs_more, missing_queries=len(missing_queries))
    return {
        "critique": critique,
        "needs_more_retrieval": needs_more,
        "missing_evidence_queries": missing_queries,
        "debate_trail": (state.get("debate_trail") or []) + [{"agent": "RedTeam", "content": critique}],
    }
