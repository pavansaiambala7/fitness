"""Activity endpoints. Every query is scoped to the authenticated user's Keycloak subject."""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.config import settings
from app.database import get_db
from app.models.activity import Activity
from app.models.outbox import OutboxEvent
from app.schemas.activity import ActivityRequest, ActivityResponse, ActivityStatsResponse
from app.services import activity_service

router = APIRouter(prefix="/api/activities", tags=["activities"])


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
    event = OutboxEvent(
        event_type=settings.rabbitmq_routing_key,
        payload=json.dumps(
            {
                "activity_id": str(activity.id),
                "user_id": user_id,
                "activity_type": body.type.value,
                "duration_minutes": body.duration_minutes,
                "calories_burned": body.calories_burned,
                "start_time": body.start_time.isoformat(),
            }
        ),
    )
    # Activity and outbox event are committed atomically: either both exist or neither does.
    db.add(activity)
    db.add(event)
    db.commit()
    db.refresh(activity)
    return activity


@router.get("", response_model=list[ActivityResponse])
@router.get("/", response_model=list[ActivityResponse], include_in_schema=False)
def list_activities(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[Activity]:
    stmt = select(Activity).where(Activity.user_id == user_id).order_by(Activity.created_at.desc())
    return list(db.scalars(stmt))


@router.get("/stats", response_model=ActivityStatsResponse)
def get_stats(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> ActivityStatsResponse:
    return activity_service.compute_stats(db, user_id)


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity(
    activity_id: uuid.UUID,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    if activity.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own activities")
    return activity
