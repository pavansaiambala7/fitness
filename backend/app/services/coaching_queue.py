"""Queue (re)generation of coaching for an activity through the transactional outbox.

The caller commits the session: the recommendation reset and the outbox event are written
in the same transaction, so a queued regeneration is never lost.
"""

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.activity import Activity
from app.models.outbox import OutboxEvent
from app.models.recommendation import Recommendation, RecommendationStatus
from app.services.coaching_graph import ADVICE_LIST_FIELDS, ADVICE_TEXT_FIELDS


def activity_event_payload(activity: Activity, reason: str = "created") -> dict[str, Any]:
    return {
        "activity_id": str(activity.id),
        "user_id": activity.user_id,
        "activity_type": activity.type.value,
        "duration_minutes": activity.duration_minutes,
        "calories_burned": activity.calories_burned,
        "start_time": activity.start_time.isoformat(),
        "reason": reason,
    }


def add_activity_event(db: Session, activity: Activity, reason: str = "created") -> None:
    db.add(
        OutboxEvent(
            event_type=settings.rabbitmq_routing_key,
            payload=json.dumps(activity_event_payload(activity, reason)),
        )
    )


def queue_regeneration(db: Session, activity: Activity, reason: str) -> Recommendation:
    """Reset (or create) the activity's recommendation as PENDING and enqueue a new event.

    The worker skips READY/FAILED recommendations, so moving the row back to PENDING is
    what allows the new event to regenerate the advice.
    """
    rec = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity.id))
    if rec is None:
        rec = Recommendation(activity_id=activity.id, user_id=activity.user_id)
        db.add(rec)
    else:
        # Clear the old advice so a stale card isn't shown as if it were current.
        for field in ADVICE_TEXT_FIELDS + ADVICE_LIST_FIELDS:
            setattr(rec, field, None)
        rec.advice_source = None
    rec.status = RecommendationStatus.PENDING
    rec.attempt_count = 0
    rec.error_message = None
    add_activity_event(db, activity, reason)
    return rec
