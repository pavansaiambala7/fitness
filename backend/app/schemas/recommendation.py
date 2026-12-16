import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.recommendation import RecommendationStatus


class RecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    activity_id: uuid.UUID
    user_id: str
    activity_type: Optional[str] = None
    # Details of the workout the advice is for.
    activity_duration_minutes: Optional[int] = None
    activity_calories_burned: Optional[int] = None
    activity_start_time: Optional[datetime] = None
    status: RecommendationStatus
    recommendation: Optional[str] = None
    diet_guidance: Optional[str] = None
    hydration_plan: Optional[str] = None
    improvements: Optional[list[Any]] = None
    suggestions: Optional[list[Any]] = None
    safety_tips: Optional[list[Any]] = None
    nutrition_tips: Optional[list[Any]] = None
    # "llm" (personalised by the AI coach) or "fallback" (generic, metric-based advice).
    advice_source: Optional[str] = None
    attempt_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ChunkResponse(BaseModel):
    """A knowledge-base chunk. The embedding vector is never sent to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: str
    source: str
    section: Optional[str] = None
    content: str
    chunk_index: int
    total_chunks: int
    score: Optional[float] = None


class RagQueryRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    query: str = Field(min_length=1, max_length=1000)
    max_results: int = Field(default=5, ge=1, le=50)
    min_score: float = Field(default=0.5, ge=-1.0, le=1.0)


class RagQueryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    query: str
    results: list[ChunkResponse]
    total_results: int


class RagStatsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_chunks: int
    by_category: dict[str, int]
    by_source: dict[str, int]


class ReindexResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunks_indexed: int
    files_indexed: int
