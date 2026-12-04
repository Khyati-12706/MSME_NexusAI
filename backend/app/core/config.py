"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the MSME Nexus AI backend."""

    app_name: str = "MSME Nexus AI"
    app_env: str = "development"
    app_version: str = "0.1.0"
    debug: bool = True
    log_level: str = "INFO"

    host: str = "127.0.0.1"
    port: int = 8000
    frontend_url: str = "http://localhost:5173"

    # Supabase Configuration (Backend only; never expose service-role key to frontend)
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    # LLM Provider Configuration (Configured in Phase 5)
    openrouter_api_key: str = ""
    groq_api_key: str = ""
    gemini_api_key: str = ""

    openrouter_model: str = "openai/gpt-4o-mini"
    groq_model: str = "openai/gpt-oss-20b"
    gemini_model: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_supabase_configured(self) -> bool:
        """Return True when Supabase URL and anon key are provided."""
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())

    @property
    def is_supabase_admin_configured(self) -> bool:
        """Return True when Supabase URL and service-role key are provided."""
        return bool(
            self.supabase_url.strip() and self.supabase_service_role_key.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
