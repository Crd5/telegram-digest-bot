from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from tgbot_digest.db.repositories import JobRepository, MessageRepository, SourceRepository
from tgbot_digest.telegram.normalization import DeletedBusinessMessages, NormalizedMessage
from tgbot_digest.worker.queue import QueuedJob, RedisJobQueue


async def ingest_normalized_update(
    session: AsyncSession,
    queue: RedisJobQueue,
    normalized: NormalizedMessage | DeletedBusinessMessages,
    *,
    max_attempts: int,
) -> None:
    message_repo = MessageRepository(session)
    if isinstance(normalized, DeletedBusinessMessages):
        await message_repo.mark_deleted(normalized.source_key, normalized.telegram_message_ids)
        return

    source = await SourceRepository(session).upsert_from_message(normalized)
    message = await message_repo.upsert_normalized(source, normalized)
    job_repo = JobRepository(session)
    index_job = await job_repo.create(
        "index_message", {"message_id": message.id}, max_attempts=max_attempts
    )
    await queue.push(QueuedJob(index_job.id, index_job.kind, index_job.payload))
    if normalized.file_id:
        media_job = await job_repo.create(
            "media", {"message_id": message.id}, max_attempts=max_attempts
        )
        await queue.push(QueuedJob(media_job.id, media_job.kind, media_job.payload))
