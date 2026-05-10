from tgbot_digest.config import Settings


def test_settings_default_to_gemini_31_flash_lite() -> None:
    settings = Settings(
        bot_token="123:token",
        owner_telegram_id=42,
        gemini_api_key="gemini-key",
        database_url="postgresql+asyncpg://user:pass@localhost:5432/app",
        redis_url="redis://localhost:6379/0",
    )

    assert settings.gemini_model == "gemini-3.1-flash-lite"
    assert settings.embedding_model == "gemini-embedding-2"
    assert settings.digest_timezone == "Europe/Moscow"
    assert settings.digest_hour == 23
    assert settings.digest_minute == 0
