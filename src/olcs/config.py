from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite+aiosqlite:///olcs.db"
    hmac_secret_key: str = "dev-secret-key-change-in-production"

    # API rate limiting: 60 requests per minute
    api_rate_limit_requests: int = 60
    api_rate_limit_window_seconds: int = 60

    # Ingestion rate limiting: 10 requests per hour
    ingestion_rate_limit_requests: int = 10
    ingestion_rate_limit_window_seconds: int = 3600

    # Bypass rate limits in tests
    testing: bool = False

    # Re-sync interval in hours (default 6)
    re_sync_interval_hours: int = 6


settings = Settings()
