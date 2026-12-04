"""Shared FastAPI dependencies for authentication and request context."""

from dataclasses import dataclass
from uuid import UUID
from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from supabase_auth.errors import AuthApiError, AuthError

from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_anon_client

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified Supabase authenticated user plus bearer access token."""

    id: UUID
    email: str
    full_name: str
    access_token: str


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Validate the Bearer JWT against Supabase Auth and return the current user."""
    if credentials is None or not credentials.credentials:
        raise AppException(
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
        )

    token = credentials.credentials
    client = get_supabase_anon_client()

    try:
        user_response = client.auth.get_user(token)
    except (AuthApiError, AuthError) as exc:
        raise AppException(
            message=f"Invalid or expired session token: {exc.message}",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN",
        ) from exc

    user = getattr(user_response, "user", None)
    if user is None:
        raise AppException(
            message="Invalid or expired session token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="INVALID_TOKEN",
        )

    metadata = getattr(user, "user_metadata", None) or {}
    return AuthenticatedUser(
        id=UUID(str(user.id)),
        email=str(user.email or ""),
        full_name=str(metadata.get("full_name", "")),
        access_token=token,
    )

