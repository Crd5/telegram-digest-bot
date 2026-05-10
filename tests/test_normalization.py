from datetime import UTC, datetime

from tgbot_digest.telegram.normalization import normalize_update_payload


def test_normalizes_business_message_with_source_key_and_text() -> None:
    payload = {
        "update_id": 100,
        "business_message": {
            "message_id": 77,
            "business_connection_id": "biz-1",
            "date": 1_715_000_000,
            "chat": {"id": 555, "type": "private", "first_name": "Client"},
            "from": {"id": 900, "is_bot": False, "first_name": "Alex"},
            "text": "Need contract update by Friday",
        },
    }

    message = normalize_update_payload(payload)

    assert message is not None
    assert message.source_key == "business:biz-1:555"
    assert message.source_type == "business_private"
    assert message.source_title == "Client"
    assert message.telegram_message_id == 77
    assert message.sent_at == datetime.fromtimestamp(1_715_000_000, UTC)
    assert message.text == "Need contract update by Friday"
    assert message.media_type is None
    assert message.file_id is None


def test_normalizes_channel_post_caption_and_permalink() -> None:
    payload = {
        "update_id": 101,
        "channel_post": {
            "message_id": 12,
            "date": 1_715_000_100,
            "chat": {
                "id": -100123,
                "type": "channel",
                "title": "Market Notes",
                "username": "market_notes",
            },
            "caption": "Chart: weekly growth",
            "photo": [{"file_id": "small"}, {"file_id": "large"}],
        },
    }

    message = normalize_update_payload(payload)

    assert message is not None
    assert message.source_key == "telegram:-100123"
    assert message.source_type == "channel"
    assert message.source_title == "Market Notes"
    assert message.text == "Chart: weekly growth"
    assert message.media_type == "photo"
    assert message.file_id == "large"
    assert message.permalink == "https://t.me/market_notes/12"
