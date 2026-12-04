"""Authentication request and response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """Payload to create a new user account via Supabase Authentication."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    """Payload to authenticate an existing user via Supabase Authentication."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserProfile(BaseModel):
    """Authenticated user profile returned to the client."""

    id: UUID
    email: EmailStr
    full_name: str = ""
    created_at: Optional[datetime] = None


class AuthResponse(BaseModel):
    """Authentication result including JWT session tokens when issued."""

    success: bool = True
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    email_confirmation_required: bool = False
    user: UserProfile
    message: str

