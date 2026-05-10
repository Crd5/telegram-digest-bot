from pathlib import Path

from tgbot_digest.services.media import cleanup_temp_file


def test_cleanup_temp_file_deletes_existing_file(tmp_path: Path) -> None:
    media_file = tmp_path / "photo.jpg"
    media_file.write_bytes(b"raw-media")

    cleanup_temp_file(media_file)

    assert not media_file.exists()


def test_cleanup_temp_file_ignores_missing_file(tmp_path: Path) -> None:
    cleanup_temp_file(tmp_path / "missing.jpg")
