"""SQLAlchemy engine, session factory and schema bootstrap."""

import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Connection, create_engine, inspect, text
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


# Databases created before Alembic was added were built by create_all() and patched by these
# statements. They are run once on such a database to bring it up to the Alembic baseline
# (revision 0001), which is then stamped instead of executed. Every statement is idempotent.
_LEGACY_COLUMN_MIGRATIONS = (
    "ALTER TABLE recommendations ADD COLUMN IF NOT EXISTS advice_source VARCHAR(20)",
    "ALTER TABLE recommendations ADD COLUMN IF NOT EXISTS profile_snapshot JSONB",
    # Advice saved before advice_source existed: label the generic fallback advice, which
    # always opens with this exact sentence, so the UI can mark it as not personalised.
    r"""UPDATE recommendations SET advice_source = 'fallback'
        WHERE advice_source IS NULL AND status = 'READY'
          AND recommendation ~ '^You completed [0-9]+ minutes of .+, burning [0-9]+ kcal \([0-9.]+ kcal/min\), which is (light|moderate|vigorous|extreme) intensity\.'""",
)

_BASELINE_REVISION = "0001"
_ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def _alembic_config(connection: Connection):
    from alembic.config import Config

    config = Config(str(_ALEMBIC_INI))
    config.attributes["connection"] = connection
    return config


def run_migrations() -> None:
    """Bring the schema to the latest Alembic revision.

    Holds an advisory lock so the API and the worker, which start together, never migrate
    at the same time. A database built by the old create_all() bootstrap (tables present,
    no alembic_version) is patched to the baseline and stamped rather than recreated.
    """
    from alembic import command

    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(:id)"), {"id": _SCHEMA_LOCK_ID})
        tables = set(inspect(conn).get_table_names())
        config = _alembic_config(conn)
        if "alembic_version" not in tables and "users" in tables:
            logger.info("Existing schema without Alembic history; stamping baseline %s", _BASELINE_REVISION)
            for statement in _LEGACY_COLUMN_MIGRATIONS:
                conn.execute(text(statement))
            command.stamp(config, _BASELINE_REVISION)
        command.upgrade(config, "head")
    logger.info("Database schema is ready")


def init_db() -> None:
    ensure_pgvector_extension()
    run_migrations()
