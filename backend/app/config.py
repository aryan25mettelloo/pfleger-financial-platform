from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret_key: str = Field(min_length=32)
    database_url: str = "sqlite:///./pfleger_financial.db"
    access_token_minutes: int = Field(default=30, ge=5, le=1440)
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = Field(default=15, ge=1, le=50)

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_example_secret(cls, value: str) -> str:
        if value.startswith("replace-this"):
            raise ValueError("Set a unique JWT_SECRET_KEY in .env before starting")
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
