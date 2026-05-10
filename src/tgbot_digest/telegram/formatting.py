from __future__ import annotations

TELEGRAM_TEXT_LIMIT = 4096


def split_telegram_text(text: str, limit: int = TELEGRAM_TEXT_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    cursor = 0
    while cursor < len(text):
        parts.append(text[cursor : cursor + limit])
        cursor += limit
    return parts
