"""Jira connector: incremental sync via JQL updated > cursor timestamp."""
from __future__ import annotations
import json
from datetime import datetime
from typing import AsyncIterator, Optional
import structlog

from app.connectors.base import BaseConnector, RawPayload
from app.core.config import get_settings

log = structlog.get_logger()
settings = get_settings()


class JiraConnector(BaseConnector):
    connector_type = "jira"

    def __init__(self, project: str) -> None:
        self._project = project
        self._jira = None

    def _get_client(self):
        if self._jira is None:
            from atlassian import Jira
            self._jira = Jira(
                url=settings.jira_url,
                username=settings.jira_email,
                password=settings.jira_token,
                cloud=True,
            )
        return self._jira

    async def fetch(self, since_cursor: Optional[str]) -> AsyncIterator[RawPayload]:
        jira = self._get_client()
        date_filter = f' AND updated >= "{since_cursor}"' if since_cursor else ""
        jql = f'project = "{self._project}"{date_filter} ORDER BY updated ASC'

        start, max_results = 0, 50
        while True:
            try:
                result = jira.jql(jql, start=start, limit=max_results, fields="summary,description,comment,status,assignee,reporter,created,updated,labels,components,issuetype")
            except Exception as exc:
                log.error("jira.fetch_error", project=self._project, error=str(exc))
                break

            issues = result.get("issues", [])
            if not issues:
                break

            for issue in issues:
                fields = issue.get("fields", {})
                key = issue["key"]
                summary = fields.get("summary", key)

                # Build rich text representation
                lines = [f"# {key}: {summary}"]
                if fields.get("description"):
                    lines.append(f"\n## Description\n{fields['description']}")
                if fields.get("comment", {}).get("comments"):
                    lines.append("\n## Comments")
                    for c in fields["comment"]["comments"]:
                        author = c.get("author", {}).get("displayName", "Unknown")
                        body = c.get("body", "")
                        created = c.get("created", "")
                        lines.append(f"**{author}** ({created[:10]}):\n{body}")

                text = "\n".join(lines)
                blob = text.encode("utf-8")

                updated_str = fields.get("updated", "")
                updated_at = None
                if updated_str:
                    try:
                        updated_at = datetime.fromisoformat(updated_str.replace("Z", "+00:00"))
                    except ValueError:
                        pass

                yield RawPayload(
                    source_id=key,
                    source_url=f"{settings.jira_url}/browse/{key}",
                    blob=blob,
                    filename=f"{key}.txt",
                    mime_type="text/plain",
                    author=fields.get("reporter", {}).get("displayName"),
                    source_modified_at=updated_at,
                    tags={
                        "project": self._project,
                        "status": fields.get("status", {}).get("name", ""),
                        "issue_type": fields.get("issuetype", {}).get("name", ""),
                        "labels": fields.get("labels", []),
                    },
                )

            if start + max_results >= result.get("total", 0):
                break
            start += max_results

    async def get_deleted_ids(self, since_cursor: Optional[str]) -> list[str]:
        return []

    def advance_cursor(self, payloads: list[RawPayload]) -> str:
        if not payloads:
            return datetime.utcnow().isoformat()
        dates = [p.source_modified_at for p in payloads if p.source_modified_at]
        if dates:
            return max(dates).strftime("%Y-%m-%d %H:%M")
        return datetime.utcnow().isoformat()
