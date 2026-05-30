# Company Intelligence Brain

AI-powered organizational knowledge management for SIX — START Hack Zurich.

## Architecture

**3-tier data model:** Bronze (raw, immutable) ? Silver (normalized documents) ? Gold (retrieval chunks)

**Agent debate loop:** Orchestrator ? Retrieval Specialist ? Analyst ? Red-Team Critic ? Final Writer

**Live connectors:** File upload, Jira (JQL incremental), Confluence (CQL incremental), MS Teams (delta token)

## Quick Start

### 1. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env
# Add your OPENAI_API_KEY (or ANTHROPIC_API_KEY) to .env

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs: http://localhost:8000/docs

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:3000

### 3. Ingest the SIX Data Pack

Go to **Admin** tab ? drag and drop the files from `SIX_Hack_Zurich-main/`, or use:

```bash
# Bulk ingest all SIX documents
cd backend && python3 -c "
import asyncio
from app.db.database import AsyncSessionLocal
from app.seed import seed_data_pack

async def main():
    async with AsyncSessionLocal() as db:
        await seed_data_pack(db)

asyncio.run(main())
"
```

### 4. Docker (optional)

```bash
cp backend/.env.example backend/.env  # add API keys
docker-compose up --build
```

## LLM Configuration (.env)

```env
# Pick ONE provider:
OPENAI_API_KEY=sk-...          # uses gpt-4o by default
ANTHROPIC_API_KEY=sk-ant-...   # set LLM_MODEL=claude-3-5-sonnet-20241022
AZURE_OPENAI_API_KEY=...       # set LLM_MODEL=azure/your-deployment-name

LLM_MODEL=gpt-4o
EMBEDDING_MODEL=text-embedding-3-small
```

If no API key is set, the system uses local `all-MiniLM-L6-v2` embeddings (no key required, first run downloads ~90MB model).

## Features

| Page | Description |
|------|-------------|
| **Chat** | Streaming Q&A with Bronze/Silver/Gold retrieval + agent debate trail |
| **Knowledge** | Browse and search all 3 tiers; filter by source/type/date |
| **Teach** | Auto-generate quizzes, flashcards, and summaries from any topic |
| **Memory** | Browse past decisions with evidence trail and Red-Team critique |
| **Admin** | File upload, connector sync, ingestion event log |
| **Metrics** | Live observability: tier counts, connector health, error rates |

## Connectors

Configure in `.env` to enable incremental sync:

- **Jira**: `JIRA_URL`, `JIRA_EMAIL`, `JIRA_TOKEN`, `JIRA_PROJECTS`
- **Confluence**: `CONFLUENCE_URL`, `CONFLUENCE_EMAIL`, `CONFLUENCE_TOKEN`, `CONFLUENCE_SPACES`
- **MS Teams**: `TEAMS_TENANT_ID`, `TEAMS_CLIENT_ID`, `TEAMS_CLIENT_SECRET`

Trigger sync via Admin page or `POST /connectors/sync`.
