from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from tgbot_digest.services.digest import DigestMessage, digest_window, group_messages_by_source


def test_digest_window_covers_last_24_hours() -> None:
    now = datetime(2026, 5, 11, 23, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    start, end = digest_window(now)

    assert end == now
    assert start == now - timedelta(hours=24)


def test_group_messages_by_source_keeps_source_order() -> None:
    messages = [
        DigestMessage(
            source_id=2,
            source_title="Second",
            message_id=20,
            sent_at=datetime(2026, 5, 11, 10, tzinfo=UTC),
            content="B",
            citation="Second #20",
        ),
        DigestMessage(
            source_id=1,
            source_title="First",
            message_id=10,
            sent_at=datetime(2026, 5, 11, 9, tzinfo=UTC),
            content="A",
            citation="First #10",
        ),
        DigestMessage(
            source_id=2,
            source_title="Second",
            message_id=21,
            sent_at=datetime(2026, 5, 11, 11, tzinfo=UTC),
            content="C",
            citation="Second #21",
        ),
    ]

    grouped = group_messages_by_source(messages)

    assert list(grouped) == ["Second", "First"]
    assert [item.message_id for item in grouped["Second"]] == [20, 21]
