"""LangGraph Orchestrator: intent routing + debate loop state machine."""
from __future__ import annotations
import json
from typing import Literal
import structlog
from langgraph.graph import StateGraph, END

from app.agents.state import AgentState
from app.agents.retrieval_specialist import retrieval_specialist_node
from app.agents.analyst import analyst_node
from app.agents.red_team import red_team_node
from app.agents.final_writer import final_writer_node
from app.agents.teaching_agent import teaching_agent_node
from app.core.llm import chat_complete, build_system_message, build_user_message

log = structlog.get_logger()

INTENT_SYSTEM = """\
Classify the user's intent into one of: "retrieve", "teach", "quiz", "chat".
- "retrieve": factual question, research, lookup
- "teach": explain a concept, summarize a topic for learning
- "quiz": generate a quiz, test knowledge
- "chat": casual conversation, greeting, meta questions

Also extract any filters the query implies:
- source: one of [upload, jira, confluence, teams] or null
- content_type: one of [pdf, spreadsheet, chat_thread, ticket, confluence_page, transcript] or null

Respond ONLY with JSON: {"intent": "...", "filters": {"source": null, "content_type": null}}
"""


async def orchestrator_node(state: AgentState) -> dict:
    question = state["user_question"]
    try:
        raw = await chat_complete([
            build_system_message(INTENT_SYSTEM),
            build_user_message(question),
        ])
        parsed = json.loads(raw)
        intent = parsed.get("intent", "retrieve")
        filters = parsed.get("filters", {})
        filters = {k: v for k, v in filters.items() if v}
    except Exception:
        intent = "retrieve"
        filters = {}

    mode = "teach" if intent in ("teach", "quiz") else "chat"
    log.info("orchestrator.classified", intent=intent, filters=filters)
    return {
        "mode": mode,
        "filters": filters,
        "retrieval_iterations": 0,
        "evidence_pack": [],
        "debate_trail": [{"agent": "Orchestrator", "content": f"Intent: {intent}. Filters: {filters}"}],
        "needs_more_retrieval": False,
        "missing_evidence_queries": [],
    }


def should_loop_retrieval(state: AgentState) -> Literal["retrieval_specialist", "final_writer"]:
    if state.get("needs_more_retrieval") and state.get("retrieval_iterations", 0) < 3:
        return "retrieval_specialist"
    return "final_writer"


def route_mode(state: AgentState) -> Literal["retrieval_specialist", "teaching_agent"]:
    if state.get("mode") == "teach":
        return "teaching_agent"
    return "retrieval_specialist"


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("orchestrator", orchestrator_node)
    graph.add_node("retrieval_specialist", retrieval_specialist_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("red_team", red_team_node)
    graph.add_node("final_writer", final_writer_node)
    graph.add_node("teaching_agent", teaching_agent_node)

    graph.set_entry_point("orchestrator")

    graph.add_conditional_edges(
        "orchestrator",
        route_mode,
        {"retrieval_specialist": "retrieval_specialist", "teaching_agent": "teaching_agent"},
    )

    graph.add_edge("retrieval_specialist", "analyst")
    graph.add_edge("analyst", "red_team")

    graph.add_conditional_edges(
        "red_team",
        should_loop_retrieval,
        {"retrieval_specialist": "retrieval_specialist", "final_writer": "final_writer"},
    )

    graph.add_edge("final_writer", END)
    graph.add_edge("teaching_agent", END)

    return graph


_compiled_graph = None


def get_graph():
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_graph().compile()
    return _compiled_graph


async def run_agent(question: str, session_id: str | None = None, filters: dict | None = None) -> AgentState:
    graph = get_graph()
    initial_state: AgentState = {
        "user_question": question,
        "session_id": session_id,
        "filters": filters or {},
        "query_variants": [],
        "evidence_pack": [],
        "retrieval_iterations": 0,
        "analyst_draft": "",
        "critique": "",
        "missing_evidence_queries": [],
        "needs_more_retrieval": False,
        "final_answer": "",
        "citations": [],
        "debate_trail": [],
        "mode": "chat",
        "quiz_output": None,
    }
    result = await graph.ainvoke(initial_state)
    return result
