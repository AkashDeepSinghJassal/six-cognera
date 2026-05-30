"""File connector: processes uploaded files from the API."""
from __future__ import annotations
from datetime import datetime
from typing import AsyncIterator, Optional

from app.connectors.base import BaseConnector, RawPayload


class FileConnector(BaseConnector):
    connector_type = "upload"

    def __init__(self, payloads: list[RawPayload]) -> None:
        self._payloads = payloads

    async def fetch(self, since_cursor: Optional[str]) -> AsyncIterator[RawPayload]:
        for p in self._payloads:
            yield p

    async def get_deleted_ids(self, since_cursor: Optional[str]) -> list[str]:
        return []

    def advance_cursor(self, payloads: list[RawPayload]) -> str:
        return datetime.utcnow().isoformat()
