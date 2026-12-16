"""User profile endpoints. The caller is always identified by the JWT ``sub`` claim."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_current_user_id
from app.config import settings
from app.database import get_db
from app.models.activity import Activity
from app.models.recommendation import Recommendation, RecommendationStatus
from app.models.user import User
from app.schemas.user import ProfileUpdateRequest, RegisterRequest, UserResponse
from app.services.coaching_queue import queue_regeneration

router = APIRouter(prefix="/api/users", tags=["users"])
logger = logging.getLogger(__name__)

# Profile fields the coaching depends on; changing one makes earlier advice stale.
PROFILE_ADVICE_FIELDS = ("weight_kg", "daily_calorie_goal", "fitness_goal")


def _find_user(db: Session, keycloak_id: str) -> User | None:
    return db.scalar(select(User).where(User.keycloak_id == keycloak_id))


def _create_user(
    db: Session,
    keycloak_id: str,
    email: str | None,
    first: str | None,
    last: str | None,
    allow_without_email: bool = False,
) -> User:
    """Insert a user, tolerating a concurrent insert of the same Keycloak subject.

    With ``allow_without_email``, an email already used by another profile (for example a
    new Keycloak account that reuses an old address) doesn't block sign-in: the profile is
    created without an email instead of failing with 409.
    """
    user = User(keycloak_id=keycloak_id, email=email, first_name=first, last_name=last)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _find_user(db, keycloak_id)
        if existing is not None:
            return existing
        # Not a race on keycloak_id, so the email must already belong to another account.
        if not allow_without_email or email is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
        logger.warning("Email of new account %s is already on another profile; creating it without email", keycloak_id)
        return _create_user(db, keycloak_id, None, first, last)
    db.refresh(user)
    return user


def _regenerate_after_profile_change(db: Session, user: User, before: dict[str, Any]) -> int:
    """Queue regeneration of advice that is stale because of the profile change.

    Weight drives the protein, carbohydrate and hydration targets; the calorie and fitness
    goals shape the advice. Only READY recommendations generated with different values are
    regenerated, newest first and capped, so one profile edit can't flood the AI coach.
    """
    current = {field: getattr(user, field) for field in PROFILE_ADVICE_FIELDS}
    if all(before[f] == current[f] for f in PROFILE_ADVICE_FIELDS):
        return 0

    rows = db.execute(
        select(Recommendation, Activity)
        .join(Activity, Activity.id == Recommendation.activity_id)
        .where(
            Recommendation.user_id == user.keycloak_id,
            Activity.user_id == user.keycloak_id,
            Recommendation.status == RecommendationStatus.READY,
        )
        .order_by(Activity.start_time.desc())
    ).all()

    queued = 0
    for rec, activity in rows:
        if queued >= settings.max_profile_regenerations:
            break
        snapshot = rec.profile_snapshot or {}
        # Older rows have no snapshot: only regenerate those if weight was just added,
        # since that is when the advice visibly lacked targets.
        if not rec.profile_snapshot:
            stale = before["weight_kg"] is None and current["weight_kg"] is not None
        else:
            stale = any(snapshot.get(f) != current[f] for f in PROFILE_ADVICE_FIELDS)
        if stale:
            queue_regeneration(db, activity, reason="profile_updated")
            queued += 1
    return queued


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_200_OK)
def register(
    body: RegisterRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    user = _find_user(db, user_id)
    if user is not None:
        return user
    return _create_user(db, user_id, body.email, body.first_name, body.last_name)


@router.get("/me", response_model=UserResponse)
def get_me(
    claims: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    user = _find_user(db, claims["sub"])
    if user is not None:
        return user
    return _create_user(
        db,
        claims["sub"],
        claims.get("email"),
        claims.get("given_name"),
        claims.get("family_name"),
        allow_without_email=True,
    )


@router.put("/profile", response_model=UserResponse)
def update_profile(
    body: ProfileUpdateRequest,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    user = _find_user(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found; call /api/users/me first")
    before = {field: getattr(user, field) for field in PROFILE_ADVICE_FIELDS}
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    queued = _regenerate_after_profile_change(db, user, before)
    db.commit()
    if queued:
        logger.info("Profile change for %s queued %d recommendation(s) for regeneration", user_id, queued)
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: str,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> User:
    if user_id != current_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own profile")
    user = _find_user(db, current_user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("/{user_id}/validate")
def validate_user(
    user_id: str,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    if user_id != current_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only validate your own account")
    return {"valid": _find_user(db, current_user_id) is not None}
