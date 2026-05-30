---
name: Company Intelligence Brain
overview: Build a full-stack AI "Company Intelligence Brain" with a Bronze/Silver/Gold 3-tier data architecture, live connectors (Jira/Confluence/Teams/file upload), a multi-agent debate-loop (Orchestrator → Retrieval Specialist → Analyst → Red-Team → Final Writer), decision memory, and a modern Next.js frontend — all on FastAPI + LangGraph + ChromaDB.
todos:
  - id: scaffold-backend
    content: "Scaffold FastAPI backend: main.py, config, project structure, requirements.txt, .env.example"
    status: completed
  - id: db-models
    content: "Define all SQLite/SQLAlchemy models: RawObject (Bronze), Document (Silver), Chunk (Gold), DecisionMemory, ConnectorCursor, IngestionEvent, ChatSession"
    status: completed
  - id: llm-embeddings-core
    content: Build core/llm.py (LiteLLM wrapper) and core/embeddings.py (abstracted embedding model)
    status: completed
  - id: connectors
    content: "Build connector framework: base connector contract + FileConnector, JiraConnector, ConfluenceConnector, TeamsConnector — each with incremental sync + checksum change detection"
    status: completed
  - id: ingestion-pipeline
    content: "Build ingestion pipeline: loaders.py (PDF/DOCX/XLSX/URL), normalizer.py (Silver), structure-aware chunker.py (Gold), idempotent processor.py with processing_version"
    status: completed
  - id: vector-store
    content: "Build retrieval layer: ChromaDB vector_store.py, hybrid retriever.py (BM25 + vector via RRF), cross-encoder reranker.py, evidence pack builder"
    status: completed
  - id: agents-langgraph
    content: "Implement LangGraph debate-loop agents: Orchestrator, RetrievalSpecialist (query rewriting + iterative retrieval), Analyst, RedTeamCritic, FinalWriter — with second-pass retrieval triggered by critique"
    status: completed
  - id: decision-memory
    content: "Implement DecisionMemory store: persist question + evidence IDs + answer + critique notes; expose /memory API for browsing past decisions"
    status: completed
  - id: api-routes
    content: "Wire FastAPI routes: /chat (SSE streaming), /ingest, /connectors/sync, /knowledge, /teach, /memory, /observability"
    status: completed
  - id: scaffold-frontend
    content: Scaffold Next.js 15 frontend with Tailwind + shadcn/ui, app router layout and nav
    status: completed
  - id: frontend-chat
    content: Build ChatWindow.tsx with streaming SSE, collapsible SourceCards with citations, debate trail toggle, and conversation history
    status: completed
  - id: frontend-knowledge
    content: "Build Knowledge Explorer: browse Bronze/Silver/Gold tiers, filter by source/type/date, semantic search"
    status: completed
  - id: frontend-teach
    content: "Build Teaching Mode: flashcards and quiz generation from any document"
    status: completed
  - id: frontend-admin
    content: "Build Admin dashboard: connector status + last sync, drag-and-drop upload, ingestion event log, observability metrics"
    status: completed
  - id: docker-compose
    content: Add docker-compose.yml for one-command local startup (backend + frontend + ChromaDB volume)
    status: completed
  - id: seed-data
    content: Pre-ingest the SIX document pack (PDFs, DOCX, XLSX, transcripts) at startup so the app is ready to demo
    status: completed
isProject: false
---

# Company Intelligence Brain — Full-Stack Agentic Architecture

## System Overview

```mermaid
flowchart TD
    subgraph sources [Data Sources]
        Files[File Upload\nPDF/DOCX/XLSX]
        Jira[Jira]
        Confluence[Confluence]
        Teams[MS Teams]
        URL[Web URLs]
    end

    subgraph connectors [Connector Layer\nIncremental Sync]
        FileConn[FileConnector]
        JiraConn[JiraConnector]
        ConfConn[ConfluenceConnector]
        TeamsConn[TeamsConnector]
    end

    subgraph bronze [Bronze Layer\nImmutable Raw Store]
        RawDB[(RawObject\nSQLite)]
        FileBlob[/Blob Files/]
    end

    subgraph silver [Silver Layer\nNormalized Documents]
        DocDB[(Document\nSQLite)]
    end

    subgraph gold [Gold Layer\nRetrieval Units]
        ChunkDB[(Chunk\nSQLite + BM25)]
        VectorDB[(ChromaDB\nVector Index)]
    end

    subgraph agents [LangGraph Agent Debate Loop]
        Orch[Orchestrator]
        RS[Retrieval Specialist]
        Analyst[Analyst]
        RedTeam[Red-Team Critic]
        Writer[Final Writer]
    end

    subgraph memory [Decision Memory]
        DecMem[(DecisionMemory\nSQLite)]
    end

    subgraph api [FastAPI]
        ChatAPI[POST /chat SSE]
        IngestAPI[POST /ingest]
        SyncAPI[POST /connectors/sync]
        KnowAPI[GET /knowledge]
        TeachAPI[POST /teach]
        MemAPI[GET /memory]
        ObsAPI[GET /observability]
    end

    subgraph frontend [Next.js Frontend]
        UIChat[Chat + Debate Trail]
        UIKnow[Knowledge Explorer]
        UITeach[Teaching Mode]
        UIAdmin[Admin Dashboard]
    end

    sources --> connectors
    connectors --> bronze
    bronze --> silver
    silver --> gold

    api --> agents
    agents --> gold
    agents --> memory

    frontend --> api
```

## 3-Tier Data Architecture

### Bronze — Raw, Immutable

Every byte received is stored as-is. Safe to reprocess at any time.

**RawObject schema:**
- `raw_id` (uuid), `source`, `source_id`, `source_url`
- `ingested_at`, `source_modified_at`
- `checksum` (SHA-256 for change detection)
- `mime_type`, `size_bytes`
- `connector_run_id`, `batch_id`
- `blob_path` (local file path or object key)

**Behaviors:** idempotent writes; skip if `checksum` unchanged.

### Silver — Normalized Documents

One universal `Document` schema regardless of source.

**Document schema:**
- `doc_id = source + ":" + source_id`
- `title`, `body_text`
- `source`, `source_url`, `content_type`
  - `pdf | spreadsheet | chat_thread | ticket | confluence_page | transcript`
- `created_at`, `updated_at`, `author`
- `tags` (project, team, product, incident_id)
- `raw_refs[]` — links back to Bronze RawObjects
- `processing_version` (bump to re-run chunking/embedding)

**Normalization rules:**
- PDF → extract text with page markers for citation
- Excel → rendered text view per sheet + JSON table artifacts per sheet
- DOCX/transcript → plain text preserving speaker turns
- Jira → description + comments + status timeline as metadata
- Confluence → body + comments + attachment pointers
- Teams → thread with participants + timestamps

### Gold — Chunks (Retrieval Units)

Structure-aware chunking — by structure first, then by token budget.

**Chunk schema:**
- `chunk_id`, `doc_id`, `chunk_index`
- `chunk_text`
- `section`, `page_number`, `turn_markers`
- `time_hint` (for recency-boosted queries)
- `processing_version`

**Chunking strategy by type:**
- PDF → by headings/paragraphs, keep `page_number`
- Confluence → by heading sections
- Jira → description block + comment blocks (separate chunks)
- Teams/chat → N-turn sliding windows preserving context

**Retrieval indexes:**
- BM25 (keyword — exact IDs, error codes, names)
- Vector (ChromaDB — semantic similarity)
- Merged via Reciprocal Rank Fusion (RRF)
- Filterable by: `source`, `content_type`, `time_range`, `tags`

---

## Ingestion Pipeline

```mermaid
flowchart LR
    ConnectorFetch[Connector Fetch\nincremental since cursor] --> Bronze
    Bronze --> Normalizer[Normalizer\nRawObject to Document]
    Normalizer --> Silver
    Silver --> Chunker[Structure-Aware\nChunker]
    Chunker --> Gold
    Gold --> Embedder[Embedder\ntext-embedding-3-small]
    Embedder --> ChromaDB[(ChromaDB)]
    Gold --> BM25[(BM25 Index)]
    Normalizer --> SQLite[(SQLite\nDoc + Chunk metadata)]
```

**Pipeline contract (all connectors must implement):**
1. `fetch(since_cursor)` → raw payloads
2. `write_bronze(payload)` → RawObject with checksum
3. `normalize(raw)` → Document
4. `chunk(doc)` → Chunks
5. `index(chunks)` → update BM25 + ChromaDB
6. `tombstone(deleted_ids)` → mark deleted, remove from indexes
7. `advance_cursor(new_cursor)` → persist checkpoint

---

## Connector Framework

Each connector maintains a `ConnectorCursor` (checkpoint) per scope:

| Connector | Scope | Cursor type |
|-----------|-------|-------------|
| FileConnector | upload batch | batch_id + file hash |
| JiraConnector | per project | JQL `updated > timestamp` |
| ConfluenceConnector | per space | CQL `lastModified > timestamp` |
| TeamsConnector | per channel | Teams delta token |

**High-signal fields per connector:**

- **Jira**: fields, description, comments, status transitions, labels, linked issues, attachments
- **Confluence**: page body, labels, comments, version history metadata, attachments
- **Teams**: channel messages, threads + replies, participants, timestamps, attachments

---

## Agent Debate Loop (LangGraph)

```mermaid
flowchart TD
    UserQuery([User Query]) --> Orchestrator
    Orchestrator -->|"classify + set filters"| RetrievalSpecialist
    RetrievalSpecialist -->|"query rewriting + hybrid search"| EvidencePack[Evidence Pack\nchunks + citations]
    EvidencePack --> Analyst
    Analyst -->|"findings + draft recommendation"| RedTeam
    RedTeam -->|"critique + missing evidence list"| CritiqueNeeded{More evidence\nneeded?}
    CritiqueNeeded -->|yes| RetrievalSpecialist
    CritiqueNeeded -->|no| FinalWriter
    FinalWriter --> Response([Grounded Response\nSummary + Evidence + Risks])
    Response --> DecisionMemory[(Decision Memory)]
```

**Agent responsibilities:**

- **Orchestrator** — classifies intent, chooses retrieval filters (source, type, time range, tags), dispatches specialists
- **Retrieval Specialist** — rewrites query (synonyms, entity hints), runs hybrid BM25+vector search, iterates if results are weak, outputs evidence pack with citation hints
- **Analyst** — synthesizes evidence into findings, identifies trends/contradictions, flags data gaps
- **Red-Team Critic** — challenges reasoning, checks claims against evidence chunks, lists counter-evidence, requests missing retrieval
- **Final Writer** — structured output: **Summary → Evidence (citations) → Recommendation → Risks/Unknowns → Next Actions**

**Rule:** no major claim without a chunk citation — otherwise mark as `[assumption]` or `[unknown]`.

---

## Decision Memory

Every completed query-answer cycle is persisted:

```
DecisionMemory:
  id, session_id
  user_question
  evidence_ids[]       ← doc_id + chunk_id refs
  retrieved_sources[]  ← titles + URLs
  final_answer
  critique_notes       ← what Red-Team contested
  outcome_notes        ← optional follow-up tracking
  created_at
```

This makes the system compound: future queries can retrieve past decisions as additional evidence.

---

## Retrieval API (internal)

`retrieve(query, filters)` returns an **Evidence Pack**:
- `chunk_text`
- `doc_id`, `title`, `source`, `source_url`
- `updated_at`, `time_hint`
- `score`, `retrieval_mode` (keyword / vector / hybrid)
- `citation_hint` (page / section / turn marker)

Supports filters: `source`, `content_type`, `time_range`, `tags`.

---

## Observability

Tracked metrics (exposed via `GET /observability`):

- **Connector health**: last sync time, success/failure count, current cursor per source
- **Ingestion lag**: source change → indexed latency
- **Tier counts**: raw objects / documents / chunks
- **Retrieval quality**: no-result query rate, top sources, recency distribution
- **Processing errors**: empty extraction, OCR failures, transcription failures

---

## Project Structure

```
starthack/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/
│   │   │   ├── chat.py           # /chat SSE streaming
│   │   │   ├── ingest.py         # /ingest file upload
│   │   │   ├── connectors.py     # /connectors/sync + status
│   │   │   ├── knowledge.py      # /knowledge search + browse tiers
│   │   │   ├── teach.py          # /teach quiz + flashcards
│   │   │   ├── memory.py         # /memory past decisions
│   │   │   └── observability.py  # /observability metrics
│   │   ├── agents/
│   │   │   ├── orchestrator.py         # LangGraph state machine + intent router
│   │   │   ├── retrieval_specialist.py # query rewriting + iterative hybrid search
│   │   │   ├── analyst.py              # evidence synthesis
│   │   │   ├── red_team.py             # critic + counter-evidence
│   │   │   ├── final_writer.py         # structured response generation
│   │   │   └── teaching_agent.py       # quiz + flashcard generation
│   │   ├── connectors/
│   │   │   ├── base.py                 # BaseConnector contract
│   │   │   ├── file_connector.py       # upload + file hash cursor
│   │   │   ├── jira_connector.py       # JQL incremental sync
│   │   │   ├── confluence_connector.py # CQL incremental sync
│   │   │   └── teams_connector.py      # delta token sync
│   │   ├── pipeline/
│   │   │   ├── loaders.py              # PyMuPDF, python-docx, openpyxl, bs4
│   │   │   ├── normalizer.py           # RawObject → Document (Silver)
│   │   │   ├── chunker.py              # structure-aware chunker (Gold)
│   │   │   └── processor.py            # orchestrates full pipeline, idempotent
│   │   ├── retrieval/
│   │   │   ├── vector_store.py         # ChromaDB wrapper
│   │   │   ├── bm25_store.py           # rank-bm25 index
│   │   │   ├── retriever.py            # hybrid RRF + filters
│   │   │   └── reranker.py             # ms-marco cross-encoder
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── llm.py                  # LiteLLM unified wrapper
│   │   │   └── embeddings.py           # embedding model abstraction
│   │   └── db/
│   │       ├── database.py             # SQLAlchemy engine + session
│   │       └── models.py               # RawObject, Document, Chunk,
│   │                                   # DecisionMemory, ConnectorCursor,
│   │                                   # IngestionEvent, ChatSession
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/
│   │   ├── chat/page.tsx           # streaming chat + debate trail
│   │   ├── knowledge/page.tsx      # Bronze/Silver/Gold explorer
│   │   ├── teach/page.tsx          # quiz + flashcard mode
│   │   ├── memory/page.tsx         # past decisions browser
│   │   ├── admin/page.tsx          # connector status + ingest dashboard
│   │   └── layout.tsx
│   ├── components/
│   │   ├── ChatWindow.tsx          # SSE streaming + citations
│   │   ├── SourceCard.tsx          # cited chunk with page/section
│   │   ├── DebateTrail.tsx         # collapsible Analyst/RedTeam trace
│   │   ├── FileUpload.tsx          # drag-and-drop
│   │   ├── QuizCard.tsx            # teaching mode
│   │   ├── TierBadge.tsx           # Bronze/Silver/Gold pill
│   │   └── ConnectorStatus.tsx     # last sync + health indicator
│   ├── package.json
│   └── tailwind.config.ts
├── data/                           # SIX document pack
└── docker-compose.yml
```

---

## Core Dependencies

**Backend** (`requirements.txt`):
- `fastapi`, `uvicorn[standard]`, `python-multipart`
- `langchain`, `langgraph`, `langchain-community`
- `litellm`
- `chromadb`
- `pymupdf`, `python-docx`, `openpyxl`, `beautifulsoup4`
- `sentence-transformers` (local embeddings + cross-encoder reranker)
- `rank-bm25`
- `sqlalchemy`, `aiosqlite`
- `httpx`, `atlassian-python-api` (Jira + Confluence), `msgraph-sdk` (Teams)
- `apscheduler` (scheduled connector syncs)

**Frontend** (`package.json`):
- `next@15`, `react`, `typescript`
- `tailwindcss`, `shadcn/ui`
- `ai` (Vercel AI SDK for streaming)
- `react-dropzone`, `react-markdown`, `recharts` (observability charts)
