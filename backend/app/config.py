from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str = ""
    supabase_secret_key: str = ""
    # Backward-compatible alias for projects still using Supabase's legacy JWT key.
    supabase_service_role_key: str = ""
    openrouter_api_key: str = ""
    embedding_model: str = "nvidia/nemotron-3.5-embed-1b:free"
    openrouter_chat_model: str = "google/gemma-4-31b-it:free"
    openrouter_daily_request_limit: int = 10
    embedding_dimensions: int = 1024
    app_access_key: str = ""
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 10
    chunk_size: int = 1000
    chunk_overlap: int = 150
    retrieval_top_k: int = 8
    min_relevance_score: float = 0.25

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def supabase_server_key(self) -> str:
        return self.supabase_secret_key or self.supabase_service_role_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
