from tgbot_digest.bot.auth import is_owner


def test_is_owner_accepts_configured_owner() -> None:
    assert is_owner(42, owner_telegram_id=42) is True


def test_is_owner_rejects_other_users() -> None:
    assert is_owner(99, owner_telegram_id=42) is False
