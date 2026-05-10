from __future__ import annotations

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from tgbot_digest.ai.gemini import GeminiClient
from tgbot_digest.db.models import Message
from tgbot_digest.db.repositories import MessageRepository, SummaryRepository
from tgbot_digest.services.citations import Citation, format_citation
from tgbot_digest.services.digest import DigestMessage, build_digest_prompt, digest_window


class SummaryService:
    def __init__(self, ai: GeminiClient) -> None:
        self.ai = ai

    async def generate_for_now(self, session: AsyncSession, now: datetime) -> str:
        start, end = digest_window(now)
        messages = await MessageRepository(session).digest_messages(start, end)
        digest_messages = [_to_digest_message(message) for message in messages]
        prompt = build_digest_prompt(digest_messages)
        summary = await self.ai.generate_text(prompt)
        await SummaryRepository(session).create(
            start,
            end,
            summary,
            source_ids=sorted({message.source_id for message in digest_messages}),
            cited_message_ids=[message.message_id for message in digest_messages],
        )
        return summary


def _to_digest_message(message: Message) -> DigestMessage:
    content = message.searchable_content
    citation = format_citation(
        Citation(
            message.source.title,
            message.telegram_message_id,
            message.sent_at,
            message.permalink,
        )
    )
    return DigestMessage(
        source_id=message.source_id,
        source_title=message.source.title,
        message_id=message.telegram_message_id,
        sent_at=message.sent_at,
        content=content,
        citation=citation,
    )
