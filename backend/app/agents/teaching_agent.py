"""Teaching Agent: generates flashcards, quizzes, and summaries from documents."""
from __future__ import annotations
import json
import structlog

from app.core.llm import chat_complete, build_system_message, build_user_message
from app.agents.state import AgentState

log = structlog.get_logger()

QUIZ_SYSTEM = """\
You are an expert educator creating learning materials from corporate knowledge.
Given text excerpts from the company knowledge base, generate a quiz.

Respond with a JSON object:
{
  "quiz": [
    {
      "question": "...",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "answer": "A",
      "explanation": "..."
    }
  ],
  "flashcards": [
    {"front": "...", "back": "..."}
  ],
  "summary": "3-5 sentence summary of the key concepts"
}

Generate 4-6 questions and 5-8 flashcards.
"""


async def teaching_agent_node(state: AgentState) -> dict:
    evidence = state.get("evidence_pack") or []
    if not evidence:
        return {
            "quiz_output": {"error": "No content found to generate learning materials."},
            "final_answer": "No content found for the requested topic.",
            "citations": [],
        }

    content = "\n\n---\n\n".join(
        f"Source: {h.get('title', 'Unknown')}\n{h['chunk_text']}"
        for h in evidence[:6]
    )

    prompt = f"Topic: {state['user_question']}\n\nContent:\n{content}"

    raw = await chat_complete([
        build_system_message(QUIZ_SYSTEM),
        build_user_message(prompt),
    ])

    try:
        quiz_output = json.loads(raw)
    except json.JSONDecodeError:
        quiz_output = {"raw": raw, "error": "Could not parse structured output"}

    summary = quiz_output.get("summary", "")
    citations = [
        {"index": i+1, "doc_id": h.get("doc_id",""), "chunk_id": h.get("chunk_id",""),
         "title": h.get("title",""), "source": h.get("source",""),
         "source_url": h.get("source_url",""), "citation_hint": h.get("citation_hint","")}
        for i, h in enumerate(evidence[:6])
    ]

    log.info("teaching_agent.done", questions=len(quiz_output.get("quiz", [])))
    return {
        "quiz_output": quiz_output,
        "final_answer": summary,
        "citations": citations,
    }
