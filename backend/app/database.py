"""SQLAlchemy engine, session factory and schema bootstrap."""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

def _with_psycopg2_driver(url: str) -> str:
    # SQLAlchemy 2.1 maps a bare postgresql:// URL to psycopg (v3); this project ships psycopg2.
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url


engine = create_engine(_with_psycopg2_driver(settings.database_url), pool_pre_ping=True, pool_size=10)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

# Arbitrary constant used to serialize schema bootstrap between the API and the worker,
# which both start at the same time and would otherwise race on CREATE TYPE / CREATE TABLE.
_SCHEMA_LOCK_ID = 74_210_001


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_pgvector_extension() -> None:
    """Create the extensions the schema relies on (pgvector, and uuid-ossp for uuid_generate_v4)."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _SCHEMA_LOCK_ID})
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"'))


def create_tables() -> None:
    """Create all tables, holding an advisory lock so concurrent processes don't collide."""
    import app.models  # noqa: F401  (registers every model on Base.metadata)

    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _SCHEMA_LOCK_ID})
        Base.metadata.create_all(bind=conn)
    logger.info("Database schema is ready")


def init_db() -> None:
    ensure_pgvector_extension()
    create_tables()
