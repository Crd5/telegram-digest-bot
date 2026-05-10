from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

MESSAGE_UPDATE_KEYS = (
    "business_message",
    "edited_business_message",
    "message",
    "edited_message",
    "channel_post",
    "edited_channel_post",
)


@dataclass(frozen=True)
class NormalizedMessage:
    source_key: str
    source_type: str
    source_title: str
    telegram_message_id: int
    sent_at: datetime
    sender: dict[str, Any] | None
    text: str | None
    media_type: str | None
    file_id: str | None
    permalink: str | None
    raw_update: dict[str, Any]


@dataclass(frozen=True)
class DeletedBusinessMessages:
    source_key: str
    telegram_message_ids: list[int]
    raw_update: dict[str, Any]


def normalize_update_payload(
    payload: dict[str, Any],
) -> NormalizedMessage | DeletedBusinessMessages | None:
    if deleted := payload.get("deleted_business_messages"):
        chat = deleted.get("chat") or {}
        connection_id = deleted.get("business_connection_id")
        if not connection_id or "id" not in chat:
            return None
        return DeletedBusinessMessages(
            source_key=f"business:{connection_id}:{chat['id']}",
            telegram_message_ids=list(deleted.get("message_ids") or []),
            raw_update=payload,
        )

    for key in MESSAGE_UPDATE_KEYS:
        message = payload.get(key)
        if message:
            return _normalize_message(key, message, payload)
    return None


def _normalize_message(
    kind: str, message: dict[str, Any], raw_update: dict[str, Any]
) -> NormalizedMessage | None:
    chat = message.get("chat") or {}
    if "id" not in chat or "message_id" not in message or "date" not in message:
        return None

    business_connection_id = message.get("business_connection_id")
    chat_id = chat["id"]
    is_business = kind in {"business_message", "edited_business_message"} or bool(
        business_connection_id
    )
    source_key = (
        f"business:{business_connection_id}:{chat_id}" if is_business else f"telegram:{chat_id}"
    )
    chat_type = str(chat.get("type") or "unknown")
    source_type = f"business_{chat_type}" if is_business else chat_type
    media_type, file_id = _media_type_and_file_id(message)

    return NormalizedMessage(
        source_key=source_key,
        source_type=source_type,
        source_title=_chat_title(chat),
        telegram_message_id=int(message["message_id"]),
        sent_at=datetime.fromtimestamp(int(message["date"]), UTC),
        sender=message.get("from") or message.get("sender_chat"),
        text=message.get("text") or message.get("caption"),
        media_type=media_type,
        file_id=file_id,
        permalink=_permalink(chat, int(message["message_id"])),
        raw_update=raw_update,
    )


def _chat_title(chat: dict[str, Any]) -> str:
    if title := chat.get("title"):
        return str(title)
    name_parts = [chat.get("first_name"), chat.get("last_name")]
    full_name = " ".join(str(part) for part in name_parts if part)
    return full_name or str(chat.get("username") or chat.get("id") or "Unknown")


def _permalink(chat: dict[str, Any], message_id: int) -> str | None:
    username = chat.get("username")
    if not username:
        return None
    return f"https://t.me/{username}/{message_id}"


def _media_type_and_file_id(message: dict[str, Any]) -> tuple[str | None, str | None]:
    if photos := message.get("photo"):
        if isinstance(photos, list) and photos:
            return "photo", photos[-1].get("file_id")
    for media_type in ("video", "animation", "audio", "voice", "video_note", "document", "sticker"):
        media = message.get(media_type)
        if isinstance(media, dict):
            return media_type, media.get("file_id")
    if message.get("poll"):
        return "poll", None
    if message.get("location"):
        return "location", None
    return None, None
