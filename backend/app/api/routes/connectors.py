"""Connector sync API: trigger syncs and view connector health."""
from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import ConnectorCursor
from app.core.config import get_settings

router = APIRouter(prefix="/connectors", tags=["connectors"])
settings = get_settings()


class SyncRequest(BaseModel):
    connector_type: str   # upload, jira, confluence, teams
    scope: str            # project key, space key, channel id


@router.post("/sync")
async def trigger_sync(body: SyncRequest, db: AsyncSession = Depends(get_db)):
    """Trigger incremental sync for a connector/scope."""
    ct = body.connector_type

    if ct == "jira":
        if not settings.jira_url:
            raise HTTPException(400, "Jira not configured")
        from app.connectors.jira_connector import JiraConnector
        connector = JiraConnector(project=body.scope)

    elif ct == "confluence":
        if not settings.confluence_url:
            raise HTTPException(400, "Confluence not configured")
        from app.connectors.confluence_connector import ConfluenceConnector
        connector = ConfluenceConnector(space=body.scope)

    elif ct == "teams":
        if not settings.teams_tenant_id:
            raise HTTPException(400, "Teams not configured")
        from app.connectors.teams_connector import TeamsConnector
        team_id, channel_id = body.scope.split("/", 1)
        connector = TeamsConnector(team_id=team_id, channel_id=channel_id)

    else:
        raise HTTPException(400, f"Unknown connector type: {ct}")

    result = await connector.sync(db, scope=body.scope)
    return result


@router.get("/status")
async def connector_status(db: AsyncSession = Depends(get_db)):
    """Return health status for all configured connectors."""
    rows = await db.scalars(select(ConnectorCursor).order_by(ConnectorCursor.last_sync_at.desc()))
    return [
        {
            "connector_type": c.connector_type,
            "scope": c.scope,
            "last_sync_at": c.last_sync_at,
            "last_sync_status": c.last_sync_status,
            "items_synced": c.items_synced,
            "last_error": c.last_error,
            "cursor_value": c.cursor_value,
        }
        for c in rows
    ]
