import enum
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RecommendationStatus(str, enum.Enum):
    PENDING = "PENDING"
    READY = "READY"
    FAILED = "FAILED"


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("uuid_generate_v4()"),
    )
    # One recommendation per activity; the unique constraint backs the worker's idempotency.
    activity_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("activities.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    status: Mapped[RecommendationStatus] = mapped_column(
        Enum(RecommendationStatus, name="recommendation_status"),
        nullable=False,
        default=RecommendationStatus.PENDING,
        server_default=RecommendationStatus.PENDING.value,
    )
    recommendation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    diet_guidance: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hydration_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    improvements: Mapped[Optional[list[Any]]] = mapped_column(JSONB, nullable=True)
    suggestions: Mapped[Optional[list[Any]]] = mapped_column(JSONB, nullable=True)
    safety_tips: Mapped[Optional[list[Any]]] = mapped_column(JSONB, nullable=True)
    nutrition_tips: Mapped[Optional[list[Any]]] = mapped_column(JSONB, nullable=True)
    # "llm" when Gemini wrote the advice, "fallback" for the generic metric-based advice.
    advice_source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    # Profile values the advice was generated with, so stale advice can be regenerated.
    profile_snapshot: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
