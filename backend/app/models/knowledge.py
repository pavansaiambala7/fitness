import uuid
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.config import settings
from app.database import Base


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    category: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # workout | diet
    source: Mapped[str] = mapped_column(String(255), index=True, nullable=False)  # filename
    section: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    total_chunks: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding = mapped_column(Vector(settings.embedding_dimension), nullable=False)
