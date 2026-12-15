"""FastAPI application entry point."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select

from app.config import settings
from app.database import SessionLocal, init_db
from app.models.knowledge import KnowledgeChunk
from app.routers import activities, recommendations, users
from app.services.outbox_publisher import outbox_relay_loop
from app.services.rag_service import rag_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("app")


def _seed_knowledge_base_if_empty() -> None:
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(KnowledgeChunk))
        if count:
            logger.info("Knowledge base already holds %d chunks", count)
            return
        logger.info("Knowledge base is empty; ingesting %s", settings.knowledge_base_path)
        rag_service.ingest_knowledge_base(db, settings.knowledge_base_path)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ensure_pgvector_extension() + Base.metadata.create_all(), serialized with the worker.
    await asyncio.to_thread(init_db)
    await asyncio.to_thread(rag_service.embed, ["warmup"])
    await asyncio.to_thread(_seed_knowledge_base_if_empty)

    relay = asyncio.create_task(outbox_relay_loop(settings), name="outbox-relay")
    try:
        yield
    finally:
        relay.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await relay


app = FastAPI(title="Fitness Tracker API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(users.router)
app.include_router(activities.router)
app.include_router(recommendations.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}
