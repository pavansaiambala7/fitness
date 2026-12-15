import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: EmailStr
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    age: Optional[int] = Field(default=None, ge=10, le=120)
    weight_kg: Optional[float] = Field(default=None, gt=0, le=500)
    height_cm: Optional[float] = Field(default=None, gt=0, le=300)
    daily_calorie_goal: Optional[int] = Field(default=None, gt=0)
    fitness_goal: Optional[str] = Field(default=None, max_length=50)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    keycloak_id: str
    email: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    age: Optional[int] = None
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None
    daily_calorie_goal: Optional[int] = None
    fitness_goal: Optional[str] = None
    role: str
    created_at: datetime
    updated_at: datetime
