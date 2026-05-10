from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject
from aiogram.types import BusinessMessagesDeleted, Message
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker

from tgbot_digest.ai.gemini import GeminiClient
from tgbot_digest.bot.auth import is_owner
from tgbot_digest.config import Settings, load_settings
from tgbot_digest.db.repositories import MessageRepository, SourceRepository, SummaryRepository
from tgbot_digest.db.session import build_sessionmaker
from tgbot_digest.services.ingest import ingest_normalized_update
from tgbot_digest.services.qa import QAService
from tgbot_digest.services.sources import SourceNotFoundError, format_sources, set_source_enabled
from tgbot_digest.services.summaries import SummaryService
from tgbot_digest.telegram.formatting import split_telegram_text
from tgbot_digest.telegram.normalization import normalize_update_payload
from tgbot_digest.worker.queue import RedisJobQueue


def build_dispatcher(
    *,
    settings: Settings,
    sessionmaker: async_sessionmaker,
    queue: RedisJobQueue,
    ai: GeminiClient,
) -> Dispatcher:
    router = Router()
    qa = QAService(ai, retrieval_limit=settings.retrieval_limit)
    summaries = SummaryService(ai)

    async def require_owner(message: Message) -> bool:
        if is_owner(
            message.from_user.id if message.from_user else None,
            owner_telegram_id=settings.owner_telegram_id,
        ):
            return True
        await message.answer("Access denied.")
        return False

    async def ingest_message(message: Message, update_key: str) -> None:
        payload = {update_key: message.model_dump(mode="json", exclude_none=True)}
        normalized = normalize_update_payload(payload)
        if normalized is None:
            return
        async with sessionmaker() as session:
            await ingest_normalized_update(
                session,
                queue,
                normalized,
                max_attempts=settings.max_job_attempts,
            )
            await session.commit()

    async def send_long(message: Message, text: str) -> None:
        for part in split_telegram_text(text):
            await message.answer(part, disable_web_page_preview=True)

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        if not await require_owner(message):
            return
        await message.answer(
            "Bot is running. Use /sources to list seen chats, /enable <id> to analyze one, "
            "/summary for a digest, /new for recent changes, and /ask <question> for Q&A."
        )

    @router.message(Command("sources"))
    async def sources(message: Message) -> None:
        if not await require_owner(message):
            return
        async with sessionmaker() as session:
            source_list = await SourceRepository(session).list_sources()
        await send_long(message, format_sources(source_list))

    @router.message(Command("enable"))
    async def enable_source(message: Message, command: CommandObject) -> None:
        if not await require_owner(message):
            return
        await _set_source_state(message, command, enabled=True)

    @router.message(Command("disable"))
    async def disable_source(message: Message, command: CommandObject) -> None:
        if not await require_owner(message):
            return
        await _set_source_state(message, command, enabled=False)

    async def _set_source_state(message: Message, command: CommandObject, *, enabled: bool) -> None:
        selector = (command.args or "").strip()
        if not selector:
            await message.answer(
                "Usage: /enable <source id or title> or /disable <source id or title>"
            )
            return
        async with sessionmaker() as session:
            repo = SourceRepository(session)
            source_list = await repo.list_sources()
            try:
                selected = set_source_enabled(source_list, selector, enabled=enabled)
            except SourceNotFoundError as error:
                await message.answer(str(error))
                return
            await repo.set_enabled(selected.id, enabled)
            await session.commit()
        state = "enabled" if enabled else "disabled"
        await message.answer(f"{selected.title} is now {state}.")

    @router.message(Command("summary"))
    async def summary(message: Message) -> None:
        if not await require_owner(message):
            return
        await message.answer("Generating summary...")
        async with sessionmaker() as session:
            now = datetime.now(ZoneInfo(settings.digest_timezone))
            summary_text = await summaries.generate_for_now(session, now)
            await session.commit()
        await send_long(message, summary_text)

    @router.message(Command("new"))
    async def new_messages(message: Message) -> None:
        if not await require_owner(message):
            return
        async with sessionmaker() as session:
            latest = await SummaryRepository(session).latest()
            after = (
                latest.window_end
                if latest
                else datetime.now(ZoneInfo(settings.digest_timezone)) - timedelta(hours=24)
            )
            messages = await MessageRepository(session).latest_message_after(after)
        if not messages:
            await message.answer("No new messages from enabled sources.")
            return
        lines = [
            f"- {item.source.title}: #{item.telegram_message_id} {item.searchable_content[:240]}"
            for item in messages[:20]
        ]
        await send_long(message, "New messages:\n" + "\n".join(lines))

    @router.message(Command("ask"))
    async def ask(message: Message, command: CommandObject) -> None:
        if not await require_owner(message):
            return
        question = (command.args or "").strip()
        if not question:
            await message.answer("Usage: /ask <question>")
            return
        await _answer_question(message, question)

    async def _answer_question(message: Message, question: str) -> None:
        await message.answer("Searching sources...")
        async with sessionmaker() as session:
            answer = await qa.answer(session, question)
        await send_long(message, answer)

    @router.business_message()
    async def business_message(message: Message) -> None:
        await ingest_message(message, "business_message")

    @router.edited_business_message()
    async def edited_business_message(message: Message) -> None:
        await ingest_message(message, "edited_business_message")

    @router.deleted_business_messages()
    async def deleted_business_messages(deleted: BusinessMessagesDeleted) -> None:
        payload = {"deleted_business_messages": deleted.model_dump(mode="json", exclude_none=True)}
        normalized = normalize_update_payload(payload)
        if normalized is None:
            return
        async with sessionmaker() as session:
            await ingest_normalized_update(
                session,
                queue,
                normalized,
                max_attempts=settings.max_job_attempts,
            )
            await session.commit()

    @router.channel_post()
    async def channel_post(message: Message) -> None:
        await ingest_message(message, "channel_post")

    @router.edited_channel_post()
    async def edited_channel_post(message: Message) -> None:
        await ingest_message(message, "edited_channel_post")

    @router.message()
    async def message(message: Message) -> None:
        if (
            message.chat.type == ChatType.PRIVATE
            and is_owner(
                message.from_user.id if message.from_user else None,
                owner_telegram_id=settings.owner_telegram_id,
            )
            and message.text
            and not message.text.startswith("/")
        ):
            await _answer_question(message, message.text)
            return
        await ingest_message(message, "message")

    dp = Dispatcher()
    dp.include_router(router)
    return dp


async def run_bot(settings: Settings | None = None) -> None:
    settings = settings or load_settings()
    bot = Bot(settings.bot_token)
    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    sessionmaker = build_sessionmaker(settings.database_url)
    queue = RedisJobQueue(redis, settings.queue_name)
    ai = GeminiClient(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        embedding_model=settings.embedding_model,
    )
    dispatcher = build_dispatcher(settings=settings, sessionmaker=sessionmaker, queue=queue, ai=ai)
    await dispatcher.start_polling(
        bot,
        allowed_updates=[
            "message",
            "edited_message",
            "channel_post",
            "edited_channel_post",
            "business_message",
            "edited_business_message",
            "deleted_business_messages",
            "business_connection",
        ],
    )


def main() -> None:
    asyncio.run(run_bot())
