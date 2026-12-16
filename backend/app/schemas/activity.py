import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.config import settings
from app.models.activity import ActivityType


class ActivityRequest(BaseModel):
    """Body for creating or editing an activity."""

    model_config = ConfigDict(from_attributes=True)

    type: ActivityType
    duration_minutes: int = Field(gt=0, le=24 * 60)
    calories_burned: int = Field(gt=0, le=20_000)
    start_time: datetime
    additional_metrics: Optional[dict[str, Any]] = None

    @field_validator("start_time")
    @classmethod
    def _start_time_not_in_future(cls, value: datetime) -> datetime:
        if value.tzinfo is None:  # treat naive timestamps as UTC
            value = value.replace(tzinfo=timezone.utc)
        latest = datetime.now(timezone.utc) + timedelta(minutes=settings.future_start_tolerance_minutes)
        if value > latest:
            raise ValueError("Start time can't be in the future")
        return value

    @model_validator(mode="after")
    def _calories_plausible_for_duration(self) -> "ActivityRequest":
        limit = settings.max_calories_per_minute
        if self.calories_burned > self.duration_minutes * limit:
            raise ValueError(
                f"{self.calories_burned} kcal in {self.duration_minutes} min is more than "
                f"{limit:g} kcal/min, which isn't physically realistic. Check the calories and duration."
            )
        return self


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


StatsPeriod = Literal["all", "week", "month"]


class PeriodTotals(BaseModel):
    total_activities: int
    total_duration_minutes: int
    total_calories_burned: int


class ActivityStatsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    period: StatsPeriod = "all"
    timezone: str = "UTC"
    # Start of the period in the user's time zone (None for "all").
    period_start: Optional[datetime] = None
    total_activities: int
    total_duration_minutes: int
    total_calories_burned: int
    avg_calories_per_activity: float
    current_streak: int
    most_common_type: Optional[str] = None
    # The same totals for the previous week/month, for comparison (None for "all").
    previous_period: Optional[PeriodTotals] = None
    # Calories burned today (user's time zone) against the profile's daily calorie goal.
    today_calories_burned: int = 0
    daily_calorie_goal: Optional[int] = None
