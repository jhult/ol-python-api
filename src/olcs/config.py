from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite+aiosqlite:///olcs.db"
    hmac_secret_key: str = "dev-secret-key-change-in-production"


settings = Settings()