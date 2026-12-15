"""Activity statistics computed from the user's real data."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.schemas.activity import ActivityStatsResponse


def compute_stats(db: Session, user_id: str) -> ActivityStatsResponse:
    total, duration, calories = db.execute(
        select(
            func.count(Activity.id),
            func.coalesce(func.sum(Activity.duration_minutes), 0),
            func.coalesce(func.sum(Activity.calories_burned), 0),
        ).where(Activity.user_id == user_id)
    ).one()

    most_common = db.execute(
        select(Activity.type, func.count(Activity.id).label("n"))
        .where(Activity.user_id == user_id)
        .group_by(Activity.type)
        .order_by(func.count(Activity.id).desc(), Activity.type)
        .limit(1)
    ).first()

    return ActivityStatsResponse(
        total_activities=int(total),
        total_duration_minutes=int(duration),
        total_calories_burned=int(calories),
        avg_calories_per_activity=round(calories / total, 1) if total else 0.0,
        current_streak=_calculate_streak(db, user_id),
        most_common_type=most_common[0].value if most_common else None,
    )


def _calculate_streak(db: Session, user_id: str, today: date | None = None) -> int:
    """Count consecutive active days ending today or yesterday (dates are in UTC)."""
    today = today or datetime.now(timezone.utc).date()
    activity_day = func.date(func.timezone("UTC", Activity.start_time))

    days: list[date] = list(
        db.scalars(
            select(activity_day)
            .where(Activity.user_id == user_id, activity_day <= today)
            .distinct()
            .order_by(activity_day.desc())
        )
    )
    if not days or days[0] < today - timedelta(days=1):
        return 0

    streak = 1
    for previous, current in zip(days, days[1:]):
        if previous - current != timedelta(days=1):
            break
        streak += 1
    return streak
