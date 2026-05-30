"""Document loaders for PDF, DOCX, XLSX, and URLs.

Each loader returns a list of pages/sheets as dicts:
  {text: str, page: int|None, sheet: str|None, extra: dict}
"""
from __future__ import annotations
import io
from pathlib import Path
from typing import Any
import structlog

log = structlog.get_logger()


def load_pdf(blob: bytes, filename: str = "") -> list[dict[str, Any]]:
    """Extract text from PDF, one entry per page with page_number."""
    import fitz  # PyMuPDF
    pages = []
    doc = fitz.open(stream=blob, filetype="pdf")
    for i, page in enumerate(doc):
        text = page.get_text("text").strip()
        if text:
            pages.append({"text": text, "page": i + 1, "sheet": None, "extra": {}})
    doc.close()
    log.info("loader.pdf", filename=filename, pages=len(pages))
    return pages


def load_docx(blob: bytes, filename: str = "") -> list[dict[str, Any]]:
    """Extract paragraphs from DOCX, grouped into a single document."""
    from docx import Document
    doc = Document(io.BytesIO(blob))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(paragraphs)
    log.info("loader.docx", filename=filename, paragraphs=len(paragraphs))
    return [{"text": full_text, "page": None, "sheet": None, "extra": {}}]


def load_xlsx(blob: bytes, filename: str = "") -> list[dict[str, Any]]:
    """Extract each sheet as a text view + JSON table artifact."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True, data_only=True)
    results = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows: list[list[Any]] = []
        for row in ws.iter_rows(values_only=True):
            row_vals = [str(v) if v is not None else "" for v in row]
            if any(v.strip() for v in row_vals):
                rows.append(row_vals)
        if not rows:
            continue
        # Text view (header + rows as TSV)
        text_lines = ["\t".join(r) for r in rows]
        text = f"Sheet: {sheet_name}\n" + "\n".join(text_lines)
        # Structured artifact
        headers = rows[0] if rows else []
        data_rows = [dict(zip(headers, r)) for r in rows[1:]]
        results.append({
            "text": text,
            "page": None,
            "sheet": sheet_name,
            "extra": {"table": {"headers": headers, "rows": data_rows}},
        })
    wb.close()
    log.info("loader.xlsx", filename=filename, sheets=len(results))
    return results


def load_url(url: str) -> list[dict[str, Any]]:
    """Scrape a web page and return clean text."""
    import httpx
    from bs4 import BeautifulSoup
    response = httpx.get(url, timeout=30, follow_redirects=True)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    text = soup.get_text(separator="\n", strip=True)
    log.info("loader.url", url=url, chars=len(text))
    return [{"text": text, "page": None, "sheet": None, "extra": {"url": url}}]


def load_text(blob: bytes, filename: str = "") -> list[dict[str, Any]]:
    text = blob.decode("utf-8", errors="replace").strip()
    return [{"text": text, "page": None, "sheet": None, "extra": {}}]


def load_blob(blob: bytes, mime_type: str, filename: str = "") -> list[dict[str, Any]]:
    """Route to the correct loader based on mime_type."""
    if mime_type == "application/pdf" or filename.endswith(".pdf"):
        return load_pdf(blob, filename)
    if mime_type in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ) or filename.endswith(".docx"):
        return load_docx(blob, filename)
    if mime_type in (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel",
    ) or filename.endswith((".xlsx", ".xls")):
        return load_xlsx(blob, filename)
    # Fallback - treat as plain text
    return load_text(blob, filename)
