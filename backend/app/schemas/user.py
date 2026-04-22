from datetime import datetime
from pydantic import BaseModel, Field
from app.models.user import UserRole


class UserCreate(BaseModel):
    phone_number: str = Field(..., max_length=20)
    full_name: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8)
    role: UserRole = UserRole.technician


class UserOut(BaseModel):
    id: int
    phone_number: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    phone_number: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: str
