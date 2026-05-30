"""Confluence connector: incremental sync via CQL lastModified > cursor."""
from __future__ import annotations
from datetime import datetime
from typing import AsyncIterator, Optional
import structlog

from app.connectors.base import BaseConnector, RawPayload
from app.core.config import get_settings

log = structlog.get_logger()
settings = get_settings()


class ConfluenceConnector(BaseConnector):
    connector_type = "confluence"

    def __init__(self, space: str) -> None:
        self._space = space
        self._confluence = None

    def _get_client(self):
        if self._confluence is None:
            from atlassian import Confluence
            self._confluence = Confluence(
                url=settings.confluence_url,
                username=settings.confluence_email,
                password=settings.confluence_token,
                cloud=True,
            )
        return self._confluence

    async def fetch(self, since_cursor: Optional[str]) -> AsyncIterator[RawPayload]:
        confluence = self._get_client()
        date_filter = f' AND lastModified >= "{since_cursor}"' if since_cursor else ""
        cql = f'space = "{self._space}" AND type = "page"{date_filter} ORDER BY lastModified ASC'

        start, limit = 0, 25
        while True:
            try:
                result = confluence.cql(cql, start=start, limit=limit, expand="body.storage,metadata.labels,version,history.createdBy")
            except Exception as exc:
                log.error("confluence.fetch_error", space=self._space, error=str(exc))
                break

            results = result.get("results", [])
            if not results:
                break

            for page in results:
                page_id = page.get("id", "")
                title = page.get("title", page_id)
                body_html = page.get("body", {}).get("storage", {}).get("value", "")

                # Strip HTML tags for plain text
                from bs4 import BeautifulSoup
                body_text = BeautifulSoup(body_html, "lxml").get_text(separator="\n", strip=True)

                labels = [l.get("name", "") for l in page.get("metadata", {}).get("labels", {}).get("results", [])]
                author = page.get("history", {}).get("createdBy", {}).get("displayName")
                last_modified_str = page.get("version", {}).get("when", "")
                last_modified = None
                if last_modified_str:
                    try:
                        last_modified = datetime.fromisoformat(last_modified_str.replace("Z", "+00:00"))
                    except ValueError:
                        pass

                text = f"# {title}\n\n{body_text}"
                blob = text.encode("utf-8")

                yield RawPayload(
                    source_id=page_id,
                    source_url=f"{settings.confluence_url}/pages/{page_id}",
                    blob=blob,
                    filename=f"{page_id}_{title[:50]}.txt",
                    mime_type="text/plain",
                    author=author,
                    source_modified_at=last_modified,
                    tags={"space": self._space, "labels": labels},
                )

            if start + limit >= result.get("totalSize", 0):
                break
            start += limit

    async def get_deleted_ids(self, since_cursor: Optional[str]) -> list[str]:
        return []

    def advance_cursor(self, payloads: list[RawPayload]) -> str:
        dates = [p.source_modified_at for p in payloads if p.source_modified_at]
        if dates:
            return max(dates).strftime("%Y-%m-%dT%H:%M:%S")
        return datetime.utcnow().isoformat()
