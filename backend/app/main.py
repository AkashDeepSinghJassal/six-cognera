"""FastAPI application entry point."""
from __future__ import annotations
import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.db.database import init_db, AsyncSessionLocal
from app.retrieval.bm25_store import get_bm25_store
from app.api.routes import chat, ingest, knowledge, teach, memory, connectors, observability

log = structlog.get_logger()
settings = get_settings()


async def _background_seed() -> None:
    """Seed the SIX data pack in the background after startup."""
    import asyncio
    await asyncio.sleep(2)  # let server fully start
    try:
        from app.seed import seed_data_pack
        async with AsyncSessionLocal() as db:
            await seed_data_pack(db)
    except Exception as exc:
        log.warning("seed.failed", error=str(exc))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    settings.ensure_dirs()
    await init_db()
    log.info("db.initialized")

    # Bootstrap BM25 from existing indexed chunks
    async with AsyncSessionLocal() as db:
        bm25 = get_bm25_store()
        await bm25.bootstrap_from_db(db)

    # NOTE: Auto-seed disabled to prevent blocking. Trigger via Admin UI or run:
    #   POST /ingest/upload  (upload files manually)
    # Uncomment to auto-seed on startup (slow on first run - downloads embedding model):
    # import asyncio
    # asyncio.create_task(_background_seed())

    yield
    # Shutdown (nothing needed for SQLite/ChromaDB)


app = FastAPI(
    title="Company Intelligence Brain",
    version="1.0.0",
    description="AI-powered organizational knowledge management with Bronze/Silver/Gold data tiers and agentic debate loop.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(ingest.router)
app.include_router(knowledge.router)
app.include_router(teach.router)
app.include_router(memory.router)
app.include_router(connectors.router)
app.include_router(observability.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}
