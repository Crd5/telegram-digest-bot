from __future__ import annotations

import argparse
import asyncio

from tgbot_digest.bot.app import run_bot
from tgbot_digest.worker.app import run_worker


def main() -> None:
    parser = argparse.ArgumentParser(description="Telegram Business digest bot")
    parser.add_argument("service", choices=("bot", "worker"))
    args = parser.parse_args()

    if args.service == "bot":
        asyncio.run(run_bot())
    elif args.service == "worker":
        asyncio.run(run_worker())
