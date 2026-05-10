from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker

from tgbot_digest.ai.gemini import GeminiClient
from tgbot_digest.config import Settings, load_settings
from tgbot_digest.db.repositories import JobRepository, MessageRepository
from tgbot_digest.db.session import build_sessionmaker
from tgbot_digest.services.media import chunk_text, cleanup_temp_file
from tgbot_digest.services.summaries import SummaryService
from tgbot_digest.telegram.downloader import download_telegram_file
from tgbot_digest.telegram.formatting import split_telegram_text
from tgbot_digest.worker.jobs import JobState, should_retry
from tgbot_digest.worker.queue import QueuedJob, RedisJobQueue

logger = logging.getLogger(__name__)


class Worker:
    def __init__(
        self,
        *,
        settings: Settings,
        bot: Bot,
        sessionmaker: async_sessionmaker,
        queue: RedisJobQueue,
        ai: GeminiClient,
    ) -> None:
        self.settings = settings
        self.bot = bot
        self.sessionmaker = sessionmaker
        self.queue = queue
        self.ai = ai
        self.summaries = SummaryService(ai)

    async def run_forever(self) -> None:
        while True:
            queued = await self.queue.pop()
            if queued is None:
                continue
            await self.handle_queued_job(queued)

    async def handle_queued_job(self, queued: QueuedJob) -> None:
        async with self.sessionmaker() as session:
            job_repo = JobRepository(session)
            job = await job_repo.get(queued.job_id)
            if job is None or job.status == "done":
                return
            await job_repo.mark_running(job)
            await session.commit()

        try:
            if queued.kind == "index_message":
                await self._handle_index_message(int(queued.payload["message_id"]))
            elif queued.kind == "media":
                await self._handle_media(int(queued.payload["message_id"]))
            elif queued.kind == "digest":
                await self._handle_digest()
            else:
                raise ValueError(f"Unknown job kind: {queued.kind}")
        except Exception as error:
            async with self.sessionmaker() as session:
                job_repo = JobRepository(session)
                job = await job_repo.get(queued.job_id)
                if job is None:
                    return
                retry = should_retry(JobState(job.kind, job.attempts, job.max_attempts), error)
                await job_repo.mark_failed(job, error, retry)
                await session.commit()
            if retry:
                await self.queue.push(queued)
            else:
                logger.exception("Job %s failed permanently", queued.job_id)
            return

        async with self.sessionmaker() as session:
            job_repo = JobRepository(session)
            job = await job_repo.get(queued.job_id)
            if job is not None:
                await job_repo.mark_done(job)
                await session.commit()

    async def _handle_index_message(self, message_id: int) -> None:
        async with self.sessionmaker() as session:
            repo = MessageRepository(session)
            message = await repo.get_message(message_id)
            if message is None:
                raise ValueError(f"Message not found: {message_id}")
            chunks = chunk_text(message.searchable_content)
            embeddings = [
                await self.ai.embed_text(f"title: Telegram message | text: {chunk}")
                for chunk in chunks
            ]
            await repo.replace_chunks(message, chunks, embeddings)
            await session.commit()

    async def _handle_media(self, message_id: int) -> None:
        async with self.sessionmaker() as session:
            repo = MessageRepository(session)
            message = await repo.get_message(message_id)
            if message is None:
                raise ValueError(f"Message not found: {message_id}")
            if not message.file_id:
                raise ValueError(f"Message has no file_id: {message_id}")
            file_id = message.file_id

        path = await download_telegram_file(self.bot, file_id, self.settings.media_tmp_dir)
        try:
            extracted = await self.ai.analyze_media(path)
        finally:
            cleanup_temp_file(path)

        async with self.sessionmaker() as session:
            repo = MessageRepository(session)
            message = await repo.get_message(message_id)
            if message is None:
                raise ValueError(f"Message not found after media analysis: {message_id}")
            await repo.update_extracted_content(message_id, extracted)
            message.extracted_content = extracted
            chunks = chunk_text(message.searchable_content)
            embeddings = [
                await self.ai.embed_text(f"title: Telegram media message | text: {chunk}")
                for chunk in chunks
            ]
            await repo.replace_chunks(message, chunks, embeddings)
            await session.commit()

    async def _handle_digest(self) -> None:
        async with self.sessionmaker() as session:
            now = datetime.now(ZoneInfo(self.settings.digest_timezone))
            summary = await self.summaries.generate_for_now(session, now)
            await session.commit()
        for part in split_telegram_text(summary):
            await self.bot.send_message(
                self.settings.owner_telegram_id, part, disable_web_page_preview=True
            )


async def enqueue_daily_digest(
    settings: Settings, sessionmaker: async_sessionmaker, queue: RedisJobQueue
) -> None:
    async with sessionmaker() as session:
        job = await JobRepository(session).create(
            "digest", {}, max_attempts=settings.max_job_attempts
        )
        await session.commit()
    await queue.push(QueuedJob(job.id, job.kind, job.payload))


async def run_worker(settings: Settings | None = None) -> None:
    settings = settings or load_settings()
    logging.basicConfig(level=logging.INFO)
    bot = Bot(settings.bot_token)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    sessionmaker = build_sessionmaker(settings.database_url)
    queue = RedisJobQueue(redis, settings.queue_name)
    ai = GeminiClient(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        embedding_model=settings.embedding_model,
    )

    scheduler = AsyncIOScheduler(timezone=ZoneInfo(settings.digest_timezone))
    scheduler.add_job(
        enqueue_daily_digest,
        "cron",
        hour=settings.digest_hour,
        minute=settings.digest_minute,
        args=[settings, sessionmaker, queue],
    )
    scheduler.start()

    worker = Worker(settings=settings, bot=bot, sessionmaker=sessionmaker, queue=queue, ai=ai)
    await worker.run_forever()


def main() -> None:
    asyncio.run(run_worker())
