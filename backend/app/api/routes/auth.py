"""Authentication routes backed by Supabase Authentication."""

from fastapi import APIRouter, Depends, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserProfile
from app.services.auth_service import (
    get_current_user_profile,
    login_user,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: RegisterRequest) -> AuthResponse:
    """Register a new MSME user account via Supabase Auth."""
    return register_user(payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest) -> AuthResponse:
    """Authenticate an existing user via Supabase Auth."""
    return login_user(payload)


@router.get("/me", response_model=UserProfile)
def read_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserProfile:
    """Return the currently authenticated user's profile."""
    return get_current_user_profile(current_user)

