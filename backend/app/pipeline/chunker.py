"""Structure-aware chunker: chunk by structure first, then by token budget."""
from __future__ import annotations
import re
from typing import Any
import structlog

log = structlog.get_logger()

MAX_TOKENS = 512
OVERLAP_TOKENS = 64
AVG_CHARS_PER_TOKEN = 4


def _approx_tokens(text: str) -> int:
    return max(1, len(text) // AVG_CHARS_PER_TOKEN)


def _split_by_tokens(
    text: str,
    max_tokens: int = MAX_TOKENS,
    overlap_tokens: int = OVERLAP_TOKENS,
) -> list[str]:
    """Split text into overlapping windows by approximate token count."""
    max_chars = max_tokens * AVG_CHARS_PER_TOKEN
    overlap_chars = overlap_tokens * AVG_CHARS_PER_TOKEN
    if len(text) <= max_chars:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = start + max_chars
        segment = text[start:end]
        # Try to break at sentence boundary
        last_period = max(segment.rfind(". "), segment.rfind("\n"))
        if last_period > max_chars // 2:
            segment = text[start : start + last_period + 1]
        chunks.append(segment.strip())
        start = start + len(segment) - overlap_chars
    return [c for c in chunks if c.strip()]


HEADING_RE = re.compile(r"^(#{1,6}\s+.+|[A-Z][A-Z\s\d:,\-]{5,60}(?:\n|$))", re.MULTILINE)


def chunk_pdf_pages(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chunk PDF pages: split each page by headings, then by token budget.
    Preserves page_number in each chunk.
    """
    chunks = []
    for page in pages:
        text: str = page["text"]
        page_num: int = page.get("page") or 0
        # Try heading-based split
        splits = HEADING_RE.split(text)
        sections = [s.strip() for s in splits if s.strip()]
        if not sections:
            sections = [text]
        section_label = ""
        for section in sections:
            if HEADING_RE.match(section):
                section_label = section.strip()
                continue
            for sub in _split_by_tokens(section):
                chunks.append({
                    "chunk_text": sub,
                    "section": section_label or None,
                    "page_number": page_num,
                    "turn_markers": None,
                    "time_hint": None,
                })
    return chunks


def chunk_docx(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Chunk DOCX by paragraphs, then by token budget."""
    chunks = []
    for page in pages:
        text = page["text"]
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        buffer = ""
        for para in paragraphs:
            if _approx_tokens(buffer + "\n" + para) > MAX_TOKENS and buffer:
                chunks.append({"chunk_text": buffer.strip(), "section": None, "page_number": None, "turn_markers": None, "time_hint": None})
                buffer = para
            else:
                buffer = (buffer + "\n" + para).strip()
        if buffer:
            chunks.append({"chunk_text": buffer, "section": None, "page_number": None, "turn_markers": None, "time_hint": None})
    return chunks


def chunk_xlsx(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each sheet becomes one or more chunks based on token budget."""
    chunks = []
    for page in pages:
        sheet = page.get("sheet", "Sheet")
        for sub in _split_by_tokens(page["text"]):
            chunks.append({"chunk_text": sub, "section": sheet, "page_number": None, "turn_markers": None, "time_hint": None})
    return chunks


def chunk_chat_thread(pages: list[dict[str, Any]], window: int = 6) -> list[dict[str, Any]]:
    """Chunk chat threads by N-turn sliding windows."""
    chunks = []
    for page in pages:
        lines = [l.strip() for l in page["text"].split("\n") if l.strip()]
        for i in range(0, max(1, len(lines) - window + 1), window // 2):
            window_lines = lines[i: i + window]
            chunks.append({
                "chunk_text": "\n".join(window_lines),
                "section": None,
                "page_number": None,
                "turn_markers": f"turns {i+1}-{i+len(window_lines)}",
                "time_hint": None,
            })
    return chunks


def chunk_pages(pages: list[dict[str, Any]], content_type: str) -> list[dict[str, Any]]:
    """Route to the right chunking strategy and add chunk_index."""
    if content_type == "pdf":
        raw = chunk_pdf_pages(pages)
    elif content_type == "spreadsheet":
        raw = chunk_xlsx(pages)
    elif content_type in ("chat_thread", "transcript"):
        raw = chunk_chat_thread(pages)
    else:
        raw = chunk_docx(pages)

    for i, chunk in enumerate(raw):
        chunk["chunk_index"] = i
        chunk["token_count"] = _approx_tokens(chunk["chunk_text"])

    log.info("chunker", content_type=content_type, chunks=len(raw))
    return raw
