import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.activity import ActivityType


class ActivityRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: ActivityType
    duration_minutes: int = Field(gt=0, le=24 * 60)
    calories_burned: int = Field(gt=0, le=20_000)
    start_time: datetime
    additional_metrics: Optional[dict[str, Any]] = None


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: str
    type: ActivityType
    duration_minutes: int
    calories_burned: int
    start_time: datetime
    additional_metrics: Optional[dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class ActivityStatsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_activities: int
    total_duration_minutes: int
    total_calories_burned: int
    avg_calories_per_activity: float
    current_streak: int
    most_common_type: Optional[str] = None
