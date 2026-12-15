"""User profile endpoints. The caller is always identified by the JWT ``sub`` claim."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_current_user_id
from app.database import get_db
from app.models.user import User
from app.schemas.user import ProfileUpdateRequest, RegisterRequest, UserResponse

router = APIRouter(prefix="/api/users", tags=["users"])


def _find_user(db: Session, keycloak_id: str) -> User | None:
    return db.scalar(select(User).where(User.keycloak_id == keycloak_id))


def _create_user(db: Session, keycloak_id: str, email: str | None, first: str | None, last: str | None) -> User:
    """Insert a user, tolerating a concurrent insert of the same Keycloak subject."""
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
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    db.refresh(user)
    return user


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
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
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
