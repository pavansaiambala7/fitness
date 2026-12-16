"""Activity endpoints. Every query is scoped to the authenticated user's Keycloak subject."""

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.database import get_db
from app.models.activity import Activity
from app.schemas.activity import ActivityRequest, ActivityResponse, ActivityStatsResponse, StatsPeriod
from app.services import activity_service
from app.services.coaching_queue import add_activity_event, queue_regeneration

router = APIRouter(prefix="/api/activities", tags=["activities"])


def _get_owned_activity(db: Session, activity_id: uuid.UUID, user_id: str) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    if activity.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own activities")
    return activity


@router.post("", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_activity(
    body: ActivityRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Activity:
    activity = Activity(
        id=uuid.uuid4(),
        user_id=user_id,
        type=body.type,
        duration_minutes=body.duration_minutes,
        calories_burned=body.calories_burned,
        start_time=body.start_time,
        additional_metrics=body.additional_metrics,
    )
    # Activity and outbox event are committed atomically: either both exist or neither does.
    db.add(activity)
    add_activity_event(db, activity)
    db.commit()
    db.refresh(activity)
    return activity


@router.get("", response_model=list[ActivityResponse])
@router.get("/", response_model=list[ActivityResponse], include_in_schema=False)
def list_activities(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[Activity]:
    stmt = select(Activity).where(Activity.user_id == user_id).order_by(Activity.start_time.desc())
    return list(db.scalars(stmt))


@router.get("/stats", response_model=ActivityStatsResponse)
def get_stats(
    period: StatsPeriod = Query("all", description="all, week (this ISO week) or month (this calendar month)"),
    tz: Optional[str] = Query(None, description="IANA time zone, e.g. Asia/Kolkata. Defaults to UTC."),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ActivityStatsResponse:
    return activity_service.compute_stats(db, user_id, period=period, tz_name=tz)


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity(
    activity_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Activity:
    return _get_owned_activity(db, activity_id, user_id)


@router.put("/{activity_id}", response_model=ActivityResponse)
def update_activity(
    activity_id: uuid.UUID,
    body: ActivityRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Activity:
    activity = _get_owned_activity(db, activity_id, user_id)
    changed = (
        activity.type != body.type
        or activity.duration_minutes != body.duration_minutes
        or activity.calories_burned != body.calories_burned
        or activity.start_time != body.start_time
        or activity.additional_metrics != body.additional_metrics
    )
    if not changed:
        return activity

    activity.type = body.type
    activity.duration_minutes = body.duration_minutes
    activity.calories_burned = body.calories_burned
    activity.start_time = body.start_time
    activity.additional_metrics = body.additional_metrics
    # The coaching was based on the old numbers, so regenerate it in the same transaction.
    queue_regeneration(db, activity, reason="edited")
    db.commit()
    db.refresh(activity)
    return activity


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_activity(
    activity_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    activity = _get_owned_activity(db, activity_id, user_id)
    # The recommendation row goes with it (ON DELETE CASCADE). An event still in flight is
    # acknowledged and dropped by the worker once it finds the activity gone.
    db.delete(activity)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
