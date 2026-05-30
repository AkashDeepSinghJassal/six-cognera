"""MS Teams connector: stub with delta-token based incremental sync.
Full implementation requires Azure app registration with Teams.ReadBasic.All permissions.
"""
from __future__ import annotations
from datetime import datetime
from typing import AsyncIterator, Optional
import structlog

from app.connectors.base import BaseConnector, RawPayload
from app.core.config import get_settings

log = structlog.get_logger()
settings = get_settings()


class TeamsConnector(BaseConnector):
    connector_type = "teams"

    def __init__(self, channel_id: str, team_id: str) -> None:
        self._channel_id = channel_id
        self._team_id = team_id

    def _get_token(self) -> str:
        import httpx
        url = f"https://login.microsoftonline.com/{settings.teams_tenant_id}/oauth2/v2.0/token"
        resp = httpx.post(url, data={
            "grant_type": "client_credentials",
            "client_id": settings.teams_client_id,
            "client_secret": settings.teams_client_secret,
            "scope": "https://graph.microsoft.com/.default",
        })
        resp.raise_for_status()
        return resp.json()["access_token"]

    async def fetch(self, since_cursor: Optional[str]) -> AsyncIterator[RawPayload]:
        if not (settings.teams_tenant_id and settings.teams_client_id):
            log.warning("teams.not_configured")
            return

        try:
            import httpx
            token = self._get_token()
            headers = {"Authorization": f"Bearer {token}"}
            base_url = f"https://graph.microsoft.com/v1.0/teams/{self._team_id}/channels/{self._channel_id}/messages"

            url = base_url
            if since_cursor:
                url = since_cursor  # delta URL

            while url:
                resp = httpx.get(url, headers=headers, timeout=30)
                resp.raise_for_status()
                data = resp.json()
                messages = data.get("value", [])

                if messages:
                    # Group into thread chunks
                    thread_lines = []
                    for msg in messages:
                        author = msg.get("from", {}).get("user", {}).get("displayName", "Unknown")
                        body = msg.get("body", {}).get("content", "")
                        ts = msg.get("createdDateTime", "")
                        thread_lines.append(f"[{ts[:19]}] {author}: {body}")

                    text = "\n".join(thread_lines)
                    blob = text.encode("utf-8")
                    thread_id = messages[0].get("id", self._channel_id)

                    yield RawPayload(
                        source_id=f"{self._team_id}_{self._channel_id}_{thread_id}",
                        source_url=f"https://teams.microsoft.com",
                        blob=blob,
                        filename=f"teams_thread_{thread_id[:20]}.txt",
                        mime_type="text/plain",
                        tags={"team_id": self._team_id, "channel_id": self._channel_id},
                    )

                url = data.get("@odata.nextLink") or data.get("@odata.deltaLink")
                if "@odata.deltaLink" in data:
                    break

        except Exception as exc:
            log.error("teams.fetch_error", error=str(exc))

    async def get_deleted_ids(self, since_cursor: Optional[str]) -> list[str]:
        return []

    def advance_cursor(self, payloads: list[RawPayload]) -> str:
        return datetime.utcnow().isoformat()
