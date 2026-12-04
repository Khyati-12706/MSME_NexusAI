"""Supabase client helpers and connectivity checks for MSME Nexus AI."""

from typing import Any
import httpx
from supabase import Client, create_client
from supabase.client import ClientOptions

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class SupabaseNotConfiguredError(RuntimeError):
    """Raised when required Supabase environment variables are missing."""


def get_supabase_anon_client() -> Client:
    """Return a Supabase client initialized with the public anon key.

    Use this client for Supabase Auth operations (signup, login, token check).
    """
    settings = get_settings()
    if not settings.is_supabase_configured:
        raise SupabaseNotConfiguredError(
            "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in backend/.env."
        )
    return create_client(settings.supabase_url, settings.supabase_anon_key)


def get_supabase_user_client(access_token: str) -> Client:
    """Return a user-scoped Supabase client so Row Level Security (RLS) is enforced."""
    settings = get_settings()
    if not settings.is_supabase_configured:
        raise SupabaseNotConfiguredError(
            "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY in backend/.env."
        )
    if not access_token:
        raise ValueError("A valid user access token is required.")

    options = ClientOptions(
        headers={"Authorization": f"Bearer {access_token}"},
        auto_refresh_token=False,
        persist_session=False,
    )
    return create_client(
        settings.supabase_url,
        settings.supabase_anon_key,
        options=options,
    )


def get_supabase_admin_client() -> Client:
    """Return a server-side Supabase client with the service-role key.

    WARNING: Never expose this client or the service-role key to the frontend.
    Use only for trusted backend administration tasks.
    """
    settings = get_settings()
    if not settings.is_supabase_admin_configured:
        raise SupabaseNotConfiguredError(
            "Supabase admin client is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in backend/.env."
        )
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def check_supabase_connection() -> dict[str, Any]:
    """Verify Supabase configuration and live reachability via Auth health endpoint."""
    settings = get_settings()
    if not settings.is_supabase_configured:
        return {
            "status": "not_configured",
            "configured": False,
            "reachable": False,
            "detail": (
                "SUPABASE_URL and SUPABASE_ANON_KEY are not set in backend/.env."
            ),
        }

    health_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/health"
    try:
        response = httpx.get(
            health_url,
            headers={"apikey": settings.supabase_anon_key},
            timeout=5.0,
        )
        if response.status_code == 200:
            return {
                "status": "connected",
                "configured": True,
                "reachable": True,
                "detail": "Supabase Auth endpoint is reachable.",
            }
        return {
            "status": "error",
            "configured": True,
            "reachable": False,
            "detail": f"Supabase returned HTTP {response.status_code}.",
        }
    except httpx.HTTPError as exc:
        logger.warning("Supabase connectivity check failed: %s", exc)
        return {
            "status": "error",
            "configured": True,
            "reachable": False,
            "detail": f"Unable to reach Supabase: {exc}",
        }

