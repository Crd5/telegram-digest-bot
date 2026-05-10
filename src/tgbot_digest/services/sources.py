from __future__ import annotations

from tgbot_digest.db.models import Source


class SourceNotFoundError(ValueError):
    pass


def set_source_enabled(sources: list[Source], selector: str, *, enabled: bool) -> Source:
    normalized = selector.strip().lower()
    for source in sources:
        if str(source.id) == normalized or source.source_key.lower() == normalized:
            source.enabled = enabled
            return source
    matches = [source for source in sources if normalized in source.title.lower()]
    if len(matches) == 1:
        matches[0].enabled = enabled
        return matches[0]
    raise SourceNotFoundError(f"Source not found: {selector}")


def format_sources(sources: list[Source]) -> str:
    if not sources:
        return "No sources seen yet. Add the bot to a chat/channel or connect it as a Business bot."
    lines = []
    for source in sources:
        marker = "enabled" if source.enabled else "disabled"
        lines.append(f"{source.id}. {source.title} ({source.type}, {marker})")
    return "\n".join(lines)
