"""Unit tests that need no database, broker or AI model.

Run from backend/:  python -m pytest tests
"""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.schemas.activity import ActivityRequest
from app.services.activity_service import period_bounds, resolve_timezone, streak_from_days
from app.services.coaching_graph import _fallback_advice, calculate_metrics


def _body(**overrides):
    body = {
        "type": "RUNNING",
        "duration_minutes": 30,
        "calories_burned": 300,
        "start_time": datetime.now(timezone.utc).isoformat(),
    }
    body.update(overrides)
    return body


def test_rejects_future_start_time():
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    with pytest.raises(ValidationError, match="future"):
        ActivityRequest(**_body(start_time=future.isoformat()))


def test_rejects_impossible_calories_for_duration():
    with pytest.raises(ValidationError, match="kcal/min"):
        ActivityRequest(**_body(duration_minutes=1, calories_burned=5000))


def test_accepts_plausible_workout():
    assert ActivityRequest(**_body(duration_minutes=60, calories_burned=900)).calories_burned == 900


def test_streak_counts_consecutive_days():
    today = date(2026, 12, 16)
    days = [today, today - timedelta(days=1), today - timedelta(days=2), today - timedelta(days=4)]
    assert streak_from_days(days, today) == 3
    assert streak_from_days([today - timedelta(days=1)], today) == 1
    assert streak_from_days([today - timedelta(days=2)], today) == 0


def test_period_bounds_week_and_month_in_user_zone():
    tz = ZoneInfo("Asia/Kolkata")
    prev, start, end = period_bounds("week", date(2026, 12, 16), tz)  # a Wednesday
    assert start == datetime(2026, 12, 14, tzinfo=tz)
    assert prev == datetime(2026, 12, 7, tzinfo=tz)
    assert end == datetime(2026, 12, 21, tzinfo=tz)
    prev, start, end = period_bounds("month", date(2026, 1, 31), tz)
    assert (prev.month, prev.year, start.month, end.month) == (12, 2025, 1, 2)
    assert period_bounds("all", date(2026, 1, 1), tz) == (None, None, None)


def test_unknown_timezone_falls_back_to_utc():
    assert resolve_timezone("Not/AZone").key == "UTC"
    assert resolve_timezone(None).key == "UTC"


def test_fallback_advice_uses_calorie_and_fitness_goals():
    state = {
        "activity": {"activity_type": "RUNNING", "duration_minutes": 30, "calories_burned": 300},
        "user_profile": {"weight_kg": 70, "daily_calorie_goal": 600, "fitness_goal": "MUSCLE_GAIN"},
    }
    metrics = calculate_metrics(state)["metrics"]
    assert metrics["calorie_goal_pct"] == 50
    advice = _fallback_advice(metrics)
    assert "50% of your daily goal of 600 kcal" in advice["recommendation"]
    assert "muscle-gain" in advice["recommendation"]
    assert "112 g of protein" in advice["diet_guidance"]
