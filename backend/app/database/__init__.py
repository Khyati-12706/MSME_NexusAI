"""Database package exports."""

from app.database.supabase_client import (
    SupabaseNotConfiguredError,
    check_supabase_connection,
    get_supabase_admin_client,
    get_supabase_anon_client,
    get_supabase_user_client,
)

__all__ = [
    "SupabaseNotConfiguredError",
    "check_supabase_connection",
    "get_supabase_admin_client",
    "get_supabase_anon_client",
    "get_supabase_user_client",
]

