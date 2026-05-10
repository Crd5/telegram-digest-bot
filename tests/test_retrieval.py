from datetime import UTC, datetime

from tgbot_digest.services.retrieval import RetrievedChunk, build_answer_prompt


def test_build_answer_prompt_includes_only_enabled_retrieved_chunks() -> None:
    chunks = [
        RetrievedChunk(
            source_title="Enabled",
            message_id=1,
            sent_at=datetime(2026, 5, 11, tzinfo=UTC),
            content="The launch moved to Friday.",
            permalink=None,
        )
    ]

    prompt = build_answer_prompt("When is launch?", chunks)

    assert "When is launch?" in prompt
    assert "The launch moved to Friday." in prompt
    assert "Enabled, 2026-05-11 00:00 UTC, #1" in prompt
    assert "Answer in detail" in prompt
