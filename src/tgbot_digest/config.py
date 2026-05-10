from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str = Field(validation_alias="BOT_TOKEN")
    owner_telegram_id: int = Field(validation_alias="OWNER_TELEGRAM_ID")
    gemini_api_key: str = Field(validation_alias="GEMINI_API_KEY")
    database_url: str = Field(validation_alias="DATABASE_URL")
    redis_url: str = Field(validation_alias="REDIS_URL")

    gemini_model: str = Field("gemini-3.1-flash-lite", validation_alias="GEMINI_MODEL")
    embedding_model: str = Field("gemini-embedding-2", validation_alias="EMBEDDING_MODEL")
    digest_timezone: str = Field("Europe/Moscow", validation_alias="DIGEST_TIMEZONE")
    digest_hour: int = Field(23, ge=0, le=23, validation_alias="DIGEST_HOUR")
    digest_minute: int = Field(0, ge=0, le=59, validation_alias="DIGEST_MINUTE")
    media_tmp_dir: Path = Field(Path("/tmp/tgbot-digest-media"), validation_alias="MEDIA_TMP_DIR")
    retrieval_limit: int = Field(12, ge=1, le=50, validation_alias="RETRIEVAL_LIMIT")
    queue_name: str = Field("tgbot-digest:jobs", validation_alias="QUEUE_NAME")
    max_job_attempts: int = Field(3, ge=1, le=10, validation_alias="MAX_JOB_ATTEMPTS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


def load_settings() -> Settings:
    return Settings()
