from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite+aiosqlite:///olcs.db"
    hmac_secret_key: str = "dev-secret-key-change-in-production"
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 3600


settings = Settings()