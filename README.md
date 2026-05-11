# Telegram Business Digest Bot

Personal Telegram Business bot that collects new messages from official Bot API updates, analyzes enabled sources with Gemini, sends a daily digest at 23:00 Europe/Moscow, and answers owner questions with citations.

## What it does

- Ingests new `business_message`, edited/deleted business messages, channel posts, and regular messages delivered to the bot.
- Lets the configured owner choose sources with `/sources`, `/enable <id>`, and `/disable <id>`.
- Uses `gemini-3.1-flash-lite` for summaries, Q&A, and temporary media analysis.
- Uses `gemini-embedding-2` and PostgreSQL `pgvector` for retrieval.
- Deletes raw media files after extracting text/description/transcript.
- Stores text and extracted media content indefinitely.

## Setup

1. Create a Telegram bot with BotFather and enable Business Mode if you want Telegram Business messages.
2. Copy `.env.example` to `.env` and fill in `BOT_TOKEN`, `OWNER_TELEGRAM_ID`, and `GEMINI_API_KEY`.
3. Start the stack:

```bash
docker compose up --build
```

The `bot` and `worker` services run `alembic upgrade head` before starting, so the initial PostgreSQL/pgvector schema is applied automatically.

## Bot commands

- `/start` shows status and command help.
- `/sources` lists chats/channels the bot has seen.
- `/enable <source>` enables a source by id, source key, or unique title fragment.
- `/disable <source>` disables a source.
- `/summary` generates a digest for the last 24 hours immediately.
- `/new` shows messages since the last generated digest.
- `/ask <question>` answers using enabled-source retrieval with citations.
- Owner private text without a slash is treated as `/ask`.

## Development

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

## Operational notes

- Telegram history before the bot is connected is not imported.
- Private chats, groups, and channels must deliver updates through official Telegram bot permissions.
- The daily worker enqueues a digest job at `DIGEST_HOUR:DIGEST_MINUTE` in `DIGEST_TIMEZONE`.
- Long Telegram responses are split into 4096-character chunks.
