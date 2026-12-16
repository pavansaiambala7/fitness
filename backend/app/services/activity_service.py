"""Activity statistics computed from the user's real data, in the user's own time zone."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.user import User
from app.schemas.activity import ActivityStatsResponse, PeriodTotals, StatsPeriod


def resolve_timezone(name: str | None) -> ZoneInfo:
    """Return the named IANA zone, falling back to UTC for a missing or unknown name."""
    if not name:
        return ZoneInfo("UTC")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def period_bounds(period: StatsPeriod, today: date, tz: ZoneInfo) -> tuple[datetime | None, datetime | None, datetime | None]:
    """Return (previous_start, start, end) of the period as aware datetimes; all None for "all"."""
    if period == "week":  # ISO week, starting Monday
        start_day = today - timedelta(days=today.weekday())
        prev_day = start_day - timedelta(days=7)
        end_day = start_day + timedelta(days=7)
    elif period == "month":
        start_day = today.replace(day=1)
        prev_day = (start_day - timedelta(days=1)).replace(day=1)
        end_day = (start_day + timedelta(days=32)).replace(day=1)
    else:
        return None, None, None

    def at_midnight(d: date) -> datetime:
        return datetime.combine(d, time.min, tzinfo=tz)

    return at_midnight(prev_day), at_midnight(start_day), at_midnight(end_day)


def _totals(db: Session, user_id: str, start: datetime | None, end: datetime) -> tuple[int, int, int]:
    conditions = [Activity.user_id == user_id, Activity.start_time < end]
    if start is not None:
        conditions.append(Activity.start_time >= start)
    total, duration, calories = db.execute(
        select(
            func.count(Activity.id),
            func.coalesce(func.sum(Activity.duration_minutes), 0),
            func.coalesce(func.sum(Activity.calories_burned), 0),
        ).where(*conditions)
    ).one()
    return int(total), int(duration), int(calories)


def compute_stats(
    db: Session,
    user_id: str,
    period: StatsPeriod = "all",
    tz_name: str | None = None,
    now: datetime | None = None,
) -> ActivityStatsResponse:
    tz = resolve_timezone(tz_name)
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(tz).date()
    prev_start, start, end = period_bounds(period, today, tz)
    # Workouts in the future are never counted (older rows may predate the validation).
    end = min(end, now) if end is not None else now

    total, duration, calories = _totals(db, user_id, start, end)

    type_conditions = [Activity.user_id == user_id, Activity.start_time < end]
    if start is not None:
        type_conditions.append(Activity.start_time >= start)
    most_common = db.execute(
        select(Activity.type, func.count(Activity.id).label("n"))
        .where(*type_conditions)
        .group_by(Activity.type)
        .order_by(func.count(Activity.id).desc(), Activity.type)
        .limit(1)
    ).first()

    previous = None
    if prev_start is not None and start is not None:
        p_total, p_duration, p_calories = _totals(db, user_id, prev_start, start)
        previous = PeriodTotals(
            total_activities=p_total, total_duration_minutes=p_duration, total_calories_burned=p_calories
        )

    today_start = datetime.combine(today, time.min, tzinfo=tz)
    _, _, today_calories = _totals(db, user_id, today_start, now)
    goal = db.scalar(select(User.daily_calorie_goal).where(User.keycloak_id == user_id))

    return ActivityStatsResponse(
        period=period,
        timezone=tz.key,
        period_start=start,
        total_activities=total,
        total_duration_minutes=duration,
        total_calories_burned=calories,
        avg_calories_per_activity=round(calories / total, 1) if total else 0.0,
        current_streak=calculate_streak(db, user_id, tz, today),
        most_common_type=most_common[0].value if most_common else None,
        previous_period=previous,
        today_calories_burned=today_calories,
        daily_calorie_goal=goal,
    )


def calculate_streak(db: Session, user_id: str, tz: ZoneInfo, today: date) -> int:
    """Count consecutive active days ending today or yesterday, as days in the user's time zone."""
    # timezone(zone, timestamptz) gives the wall-clock time in that zone.
    activity_day = func.date(func.timezone(tz.key, Activity.start_time))

    days: list[date] = list(
        db.scalars(
            select(activity_day)
            .where(Activity.user_id == user_id, activity_day <= today)
            .distinct()
            .order_by(activity_day.desc())
        )
    )
    return streak_from_days(days, today)


def streak_from_days(days: list[date], today: date) -> int:
    """Streak length from distinct active days sorted newest first."""
    if not days or days[0] < today - timedelta(days=1):
        return 0
    streak = 1
    for previous, current in zip(days, days[1:]):
        if previous - current != timedelta(days=1):
            break
        streak += 1
    return streak
