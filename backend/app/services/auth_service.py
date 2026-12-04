"""Authentication service backed by Supabase Auth."""

from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError
from supabase_auth.errors import AuthApiError, AuthError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.supabase_client import (
    get_supabase_anon_client,
    get_supabase_user_client,
)
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserProfile

logger = get_logger(__name__)


def _sync_public_user_row(
    access_token: str, user_id: UUID, email: str, full_name: str
) -> None:
    """Ensure the public.users mirror row exists for the authenticated user."""
    try:
        user_client = get_supabase_user_client(access_token)
        user_client.table("users").upsert(
            {
                "id": str(user_id),
                "email": email,
                "full_name": full_name,
            },
            on_conflict="id",
        ).execute()
    except APIError as exc:
        logger.warning("Could not upsert public.users row: %s", exc.message)


def register_user(payload: RegisterRequest) -> AuthResponse:
    """Register a new user via Supabase Authentication."""
    client = get_supabase_anon_client()
    try:
        auth_res = client.auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
                "options": {
                    "data": {
                        "full_name": payload.full_name.strip(),
                    }
                },
            }
        )
    except (AuthApiError, AuthError) as exc:
        raise AppException(
            message=exc.message or "Unable to register user.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="AUTH_REGISTRATION_FAILED",
        ) from exc

    user = getattr(auth_res, "user", None)
    if user is None:
        raise AppException(
            message="Registration did not return a user record.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="AUTH_REGISTRATION_FAILED",
        )

    user_id = UUID(str(user.id))
    session = getattr(auth_res, "session", None)
    access_token = getattr(session, "access_token", None) if session else None
    refresh_token = getattr(session, "refresh_token", None) if session else None

    if access_token:
        _sync_public_user_row(
            access_token=access_token,
            user_id=user_id,
            email=str(user.email or payload.email),
            full_name=payload.full_name.strip(),
        )
        message = "Account registered and signed in successfully."
        email_confirmation_required = False
    else:
        message = (
            "Account created. Please verify your email address before signing in."
        )
        email_confirmation_required = True

    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        email_confirmation_required=email_confirmation_required,
        user=UserProfile(
            id=user_id,
            email=str(user.email or payload.email),
            full_name=payload.full_name.strip(),
            created_at=getattr(user, "created_at", None),
        ),
        message=message,
    )


def login_user(payload: LoginRequest) -> AuthResponse:
    """Authenticate an existing user via Supabase Authentication."""
    client = get_supabase_anon_client()
    try:
        auth_res = client.auth.sign_in_with_password(
            {
                "email": payload.email,
                "password": payload.password,
            }
        )
    except (AuthApiError, AuthError) as exc:
        raise AppException(
            message=exc.message or "Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_CREDENTIALS",
        ) from exc

    user = getattr(auth_res, "user", None)
    session = getattr(auth_res, "session", None)
    if user is None or session is None or not getattr(session, "access_token", None):
        raise AppException(
            message="Invalid credentials or email verification pending.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_CREDENTIALS",
        )

    metadata = getattr(user, "user_metadata", None) or {}
    full_name = str(metadata.get("full_name", ""))
    user_id = UUID(str(user.id))

    _sync_public_user_row(
        access_token=session.access_token,
        user_id=user_id,
        email=str(user.email or payload.email),
        full_name=full_name,
    )

    return AuthResponse(
        access_token=session.access_token,
        refresh_token=getattr(session, "refresh_token", None),
        email_confirmation_required=False,
        user=UserProfile(
            id=user_id,
            email=str(user.email or payload.email),
            full_name=full_name,
            created_at=getattr(user, "created_at", None),
        ),
        message="Login successful.",
    )


def get_current_user_profile(current_user: AuthenticatedUser) -> UserProfile:
    """Fetch the authenticated user's profile from public.users (fallback to JWT metadata)."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("users")
            .select("id, email, full_name, created_at")
            .eq("id", str(current_user.id))
            .limit(1)
            .execute()
        )
        rows = res.data or []
        if rows:
            row = rows[0]
            return UserProfile(
                id=UUID(row["id"]),
                email=row["email"],
                full_name=row.get("full_name", ""),
                created_at=row.get("created_at"),
            )
    except APIError as exc:
        logger.warning("Falling back to JWT claims for user %s: %s", current_user.id, exc.message)

    return UserProfile(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
    )

