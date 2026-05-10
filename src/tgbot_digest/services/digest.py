from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class DigestMessage:
    source_id: int
    source_title: str
    message_id: int
    sent_at: datetime
    content: str
    citation: str


def digest_window(now: datetime) -> tuple[datetime, datetime]:
    return now - timedelta(hours=24), now


def group_messages_by_source(
    messages: list[DigestMessage],
) -> OrderedDict[str, list[DigestMessage]]:
    grouped: OrderedDict[str, list[DigestMessage]] = OrderedDict()
    for message in messages:
        grouped.setdefault(message.source_title, []).append(message)
    return grouped


def build_digest_prompt(messages: list[DigestMessage]) -> str:
    if not messages:
        return "No messages were collected from enabled sources in the last 24 hours."

    sections: list[str] = []
    for source_title, source_messages in group_messages_by_source(messages).items():
        body = "\n".join(
            f"- {item.sent_at.isoformat()} {item.citation}: {item.content}"
            for item in source_messages
        )
        sections.append(f"Source: {source_title}\n{body}")

    return (
        "Write a detailed daily Telegram digest in Russian, grouped by source. "
        "For every source include key points, decisions, action items, notable links or media, "
        "and cite message references exactly as provided.\n\n" + "\n\n".join(sections)
    )
