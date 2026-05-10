from datetime import UTC, datetime

from tgbot_digest.services.citations import Citation, format_citation, render_citations


def test_format_citation_prefers_permalink() -> None:
    citation = Citation(
        source_title="Market Notes",
        message_id=12,
        sent_at=datetime(2026, 5, 11, 8, 30, tzinfo=UTC),
        permalink="https://t.me/market_notes/12",
    )

    assert (
        format_citation(citation)
        == "[Market Notes, 2026-05-11 08:30 UTC, #12](https://t.me/market_notes/12)"
    )


def test_render_citations_deduplicates_by_source_and_message() -> None:
    first = Citation("A", 1, datetime(2026, 5, 11, tzinfo=UTC), None)
    duplicate = Citation("A", 1, datetime(2026, 5, 11, tzinfo=UTC), None)
    second = Citation("A", 2, datetime(2026, 5, 11, tzinfo=UTC), None)

    rendered = render_citations([first, duplicate, second])

    assert rendered.count("A, 2026-05-11 00:00 UTC, #1") == 1
    assert rendered.count("A, 2026-05-11 00:00 UTC, #2") == 1
