from __future__ import annotations

from pathlib import Path

from aiogram import Bot


async def download_telegram_file(bot: Bot, file_id: str, tmp_dir: Path) -> Path:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    file = await bot.get_file(file_id)
    suffix = Path(file.file_path or "").suffix
    destination = tmp_dir / f"{file.file_unique_id or file.file_id}{suffix}"
    await bot.download_file(file.file_path, destination=destination)
    return destination
