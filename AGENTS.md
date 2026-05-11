# Agent Handoff Notes

This repository contains a personal Telegram Business digest bot. Use this file as the first stop before making changes or operating the deployment.

## Current State

- Active branch: `feature/telegram-business-digest-bot`.
- Remote: `https://github.com/Crd5/telegram-digest-bot.git`.
- Production host: `crd5@crd5.dev`.
- Production path: `/home/crd5/projects/telegram-digest-bot`.
- Production uses legacy `docker-compose` v1, not the `docker compose` v2 plugin.
- Docker requires sudo on the production host.
- The bot was deployed and started with containers:
  - `telegram-digest-bot_bot_1`
  - `telegram-digest-bot_worker_1`
  - `telegram-digest-bot_postgres_1`
  - `telegram-digest-bot_redis_1`
- Database migration applied: `0001_initial`.
- Telegram `getMe` was verified for bot username `digesting_bot`.

## Do Not Leak Secrets

- Do not commit `.env`.
- Do not print token values in logs, summaries, or final answers.
- Production secrets live at `/home/crd5/projects/telegram-digest-bot/.env` with `0600` permissions.
- The initial Telegram and Gemini keys were pasted in chat during deployment. Recommend rotating them before any public handoff.

Required production env keys:

```dotenv
BOT_TOKEN=
OWNER_TELEGRAM_ID=
GEMINI_API_KEY=
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/tgbot_digest
REDIS_URL=redis://redis:6379/0
GEMINI_MODEL=gemini-3.1-flash-lite
EMBEDDING_MODEL=gemini-embedding-2
DIGEST_TIMEZONE=Europe/Moscow
DIGEST_HOUR=23
DIGEST_MINUTE=0
MEDIA_TMP_DIR=/tmp/tgbot-digest-media
RETRIEVAL_LIMIT=12
MAX_JOB_ATTEMPTS=3
```

## Architecture

- `src/tgbot_digest/bot/app.py`: aiogram bot, owner auth, commands, Telegram update ingestion.
- `src/tgbot_digest/worker/app.py`: Redis job worker, media extraction, message indexing, daily summary scheduler.
- `src/tgbot_digest/ai/gemini.py`: Gemini text, embedding, and media adapter.
- `src/tgbot_digest/db/models.py`: SQLAlchemy models for sources, messages, chunks, summaries, jobs.
- `src/tgbot_digest/db/repositories.py`: database read/write boundaries.
- `src/tgbot_digest/telegram/normalization.py`: converts Bot API updates into internal message records.
- `migrations/versions/0001_initial.py`: PostgreSQL schema and `pgvector` extension.

Data flow:

1. Bot receives Telegram updates from official Bot API/Business Bot access.
2. Bot normalizes the update and upserts `sources`/`messages`.
3. Bot enqueues Redis jobs for indexing and media analysis.
4. Worker downloads media temporarily when needed, sends it to Gemini, stores extracted text only, deletes raw media, and refreshes embeddings.
5. `/ask` retrieves enabled-source chunks with pgvector/full-text filtering and asks Gemini for a cited answer.
6. Worker schedules a digest job daily at `23:00 Europe/Moscow`.

## Local Development

Use Python 3.12.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

Before claiming completion, run at least:

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

Useful smoke checks:

```bash
.venv/bin/python -m compileall -q src tests migrations
.venv/bin/alembic upgrade head --sql
docker compose config
```

Local `docker compose config` needs a local `.env`; copying `.env.example` to `.env` is enough for validation, but never commit `.env`.

## Production Operations

All commands below run on `crd5.dev`.

```bash
cd /home/crd5/projects/telegram-digest-bot
git status --short --branch
sudo docker-compose ps
sudo docker-compose logs --tail=120 bot
sudo docker-compose logs --tail=120 worker
```

Deploy latest pushed branch:

```bash
cd /home/crd5/projects/telegram-digest-bot
git fetch origin feature/telegram-business-digest-bot
git checkout feature/telegram-business-digest-bot
git pull --ff-only
sudo docker-compose build
sudo docker-compose up -d postgres redis
sudo docker-compose run --rm bot alembic upgrade head
sudo docker-compose up -d bot worker
sudo docker-compose ps
```

Check Telegram token without exposing it:

```bash
cd /home/crd5/projects/telegram-digest-bot
set -a; . ./.env; set +a
curl -fsS "https://api.telegram.org/bot${BOT_TOKEN}/getMe" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); r=d.get('result') or {}; print(d.get('ok'), r.get('username'), r.get('id'))"
```

Check migration:

```bash
sudo docker-compose exec -T postgres \
  psql -U postgres -d tgbot_digest -Atc "select version_num from alembic_version"
```

## Known Constraints

- No automatic historical backfill. The bot only knows messages delivered after it is connected or added.
- Telegram sources appear in `/sources` only after the bot sees at least one update from them.
- Official Bot API access is used. Do not add MTProto/user-client scraping unless the product decision changes.
- Raw media must remain temporary. Store extracted text/description/transcript, not downloaded media files.
- PostgreSQL and Redis use Docker volumes. Be careful with destructive compose commands.
- `docker compose` v2 may work locally, but production currently uses `docker-compose` v1.
