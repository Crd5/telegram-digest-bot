from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True)
class Citation:
    source_title: str
    message_id: int
    sent_at: datetime
    permalink: str | None


def format_citation(citation: Citation) -> str:
    sent_at = citation.sent_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    label = f"{citation.source_title}, {sent_at}, #{citation.message_id}"
    if citation.permalink:
        return f"[{label}]({citation.permalink})"
    return label


def render_citations(citations: list[Citation]) -> str:
    seen: set[tuple[str, int]] = set()
    rendered: list[str] = []
    for citation in citations:
        key = (citation.source_title, citation.message_id)
        if key in seen:
            continue
        seen.add(key)
        rendered.append(format_citation(citation))
    return "\n".join(f"- {item}" for item in rendered)
