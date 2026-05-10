from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import and_, desc, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from tgbot_digest.db.models import DailySummary, Job, Message, MessageChunk, Source, utcnow
from tgbot_digest.telegram.normalization import NormalizedMessage


class SourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert_from_message(self, message: NormalizedMessage) -> Source:
        stmt = (
            insert(Source)
            .values(
                source_key=message.source_key,
                title=message.source_title,
                type=message.source_type,
                enabled=False,
                first_seen_at=message.sent_at,
                last_seen_at=message.sent_at,
            )
            .on_conflict_do_update(
                index_elements=[Source.source_key],
                set_={
                    "title": message.source_title,
                    "type": message.source_type,
                    "last_seen_at": message.sent_at,
                },
            )
            .returning(Source)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def list_sources(self) -> list[Source]:
        result = await self.session.execute(select(Source).order_by(Source.id))
        return list(result.scalars())

    async def set_enabled(self, source_id: int, enabled: bool) -> Source | None:
        result = await self.session.execute(
            update(Source).where(Source.id == source_id).values(enabled=enabled).returning(Source)
        )
        return result.scalar_one_or_none()


class MessageRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert_normalized(self, source: Source, normalized: NormalizedMessage) -> Message:
        stmt = (
            insert(Message)
            .values(
                source_id=source.id,
                telegram_message_id=normalized.telegram_message_id,
                sent_at=normalized.sent_at,
                sender=normalized.sender,
                text=normalized.text,
                media_type=normalized.media_type,
                file_id=normalized.file_id,
                permalink=normalized.permalink,
                raw_update=normalized.raw_update,
                updated_at=utcnow(),
            )
            .on_conflict_do_update(
                constraint="uq_messages_source_message",
                set_={
                    "text": normalized.text,
                    "media_type": normalized.media_type,
                    "file_id": normalized.file_id,
                    "permalink": normalized.permalink,
                    "raw_update": normalized.raw_update,
                    "updated_at": utcnow(),
                    "is_deleted": False,
                },
            )
            .returning(Message)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def mark_deleted(self, source_key: str, telegram_message_ids: Sequence[int]) -> int:
        if not telegram_message_ids:
            return 0
        stmt = (
            update(Message)
            .where(
                and_(
                    Message.source_id == Source.id,
                    Source.source_key == source_key,
                    Message.telegram_message_id.in_(telegram_message_ids),
                )
            )
            .values(is_deleted=True, updated_at=utcnow())
        )
        result = await self.session.execute(stmt)
        return result.rowcount or 0

    async def update_extracted_content(self, message_id: int, extracted_content: str) -> None:
        await self.session.execute(
            update(Message)
            .where(Message.id == message_id)
            .values(extracted_content=extracted_content, updated_at=utcnow())
        )

    async def get_message(self, message_id: int) -> Message | None:
        return await self.session.get(Message, message_id)

    async def get_message_source(self, message_id: int) -> tuple[Message, Source] | None:
        result = await self.session.execute(
            select(Message, Source).join(Source).where(Message.id == message_id)
        )
        row = result.one_or_none()
        return (row[0], row[1]) if row else None

    async def replace_chunks(
        self, message: Message, chunks: Sequence[str], embeddings: Sequence[list[float]]
    ) -> None:
        await self.session.execute(
            text("DELETE FROM message_chunks WHERE message_id = :id"), {"id": message.id}
        )
        for index, content in enumerate(chunks):
            embedding = embeddings[index] if index < len(embeddings) else None
            self.session.add(
                MessageChunk(
                    message_id=message.id, chunk_index=index, content=content, embedding=embedding
                )
            )

    async def digest_messages(self, start: datetime, end: datetime) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .join(Source)
            .options(selectinload(Message.source))
            .where(
                Source.enabled.is_(True),
                Message.is_deleted.is_(False),
                Message.sent_at >= start,
                Message.sent_at <= end,
                or_(Message.text.is_not(None), Message.extracted_content.is_not(None)),
            )
            .order_by(Source.id, Message.sent_at)
        )
        return list(result.scalars())

    async def search_chunks(
        self, query: str, embedding: list[float], limit: int
    ) -> list[tuple[MessageChunk, Message, Source]]:
        terms = [term for term in query.split() if len(term) >= 3]
        text_filter = (
            or_(*(MessageChunk.content.ilike(f"%{term}%") for term in terms)) if terms else True
        )
        result = await self.session.execute(
            select(MessageChunk, Message, Source)
            .join(Message, Message.id == MessageChunk.message_id)
            .join(Source, Source.id == Message.source_id)
            .where(Source.enabled.is_(True), Message.is_deleted.is_(False), text_filter)
            .order_by(MessageChunk.embedding.cosine_distance(embedding))
            .limit(limit)
        )
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def latest_message_after(self, after: datetime) -> list[Message]:
        result = await self.session.execute(
            select(Message)
            .join(Source)
            .options(selectinload(Message.source))
            .where(Source.enabled.is_(True), Message.sent_at > after, Message.is_deleted.is_(False))
            .order_by(desc(Message.sent_at))
        )
        return list(result.scalars())


class SummaryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def latest(self) -> DailySummary | None:
        result = await self.session.execute(
            select(DailySummary).order_by(desc(DailySummary.created_at)).limit(1)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        window_start: datetime,
        window_end: datetime,
        summary_text: str,
        source_ids: Sequence[int],
        cited_message_ids: Sequence[int],
    ) -> DailySummary:
        summary = DailySummary(
            window_start=window_start,
            window_end=window_end,
            text=summary_text,
            source_ids=list(source_ids),
            cited_message_ids=list(cited_message_ids),
        )
        self.session.add(summary)
        await self.session.flush()
        return summary


class JobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, kind: str, payload: dict, max_attempts: int = 3) -> Job:
        job = Job(kind=kind, payload=payload, max_attempts=max_attempts)
        self.session.add(job)
        await self.session.flush()
        return job

    async def get(self, job_id: int) -> Job | None:
        return await self.session.get(Job, job_id)

    async def mark_running(self, job: Job) -> None:
        job.status = "running"
        job.attempts += 1
        job.updated_at = utcnow()

    async def mark_done(self, job: Job) -> None:
        job.status = "done"
        job.error_text = None
        job.updated_at = utcnow()

    async def mark_failed(self, job: Job, error: Exception, retry: bool) -> None:
        job.status = "queued" if retry else "failed"
        job.error_text = str(error)
        job.updated_at = utcnow()
