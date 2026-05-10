from datetime import UTC, datetime

import pytest

from tgbot_digest.db.models import Source
from tgbot_digest.services.sources import SourceNotFoundError, set_source_enabled


def test_set_source_enabled_by_numeric_id() -> None:
    sources = [
        Source(
            id=1,
            source_key="telegram:-1001",
            title="Alpha",
            type="channel",
            enabled=False,
            first_seen_at=datetime.now(UTC),
            last_seen_at=datetime.now(UTC),
        )
    ]

    source = set_source_enabled(sources, "1", enabled=True)

    assert source.enabled is True


def test_set_source_enabled_by_title_fragment() -> None:
    sources = [
        Source(
            id=7,
            source_key="business:biz:42",
            title="Important Client",
            type="business_private",
            enabled=True,
            first_seen_at=datetime.now(UTC),
            last_seen_at=datetime.now(UTC),
        )
    ]

    source = set_source_enabled(sources, "client", enabled=False)

    assert source.enabled is False


def test_set_source_enabled_raises_for_unknown_selector() -> None:
    with pytest.raises(SourceNotFoundError):
        set_source_enabled([], "missing", enabled=True)
