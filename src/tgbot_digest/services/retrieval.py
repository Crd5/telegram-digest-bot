from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from tgbot_digest.services.citations import Citation, format_citation


@dataclass(frozen=True)
class RetrievedChunk:
    source_title: str
    message_id: int
    sent_at: datetime
    content: str
    permalink: str | None

    @property
    def citation(self) -> Citation:
        return Citation(self.source_title, self.message_id, self.sent_at, self.permalink)


def build_answer_prompt(question: str, chunks: list[RetrievedChunk]) -> str:
    evidence = "\n\n".join(
        f"Evidence {index}: {format_citation(chunk.citation)}\n{chunk.content}"
        for index, chunk in enumerate(chunks, start=1)
    )
    return (
        "Answer in detail in Russian using only the evidence below. "
        "Cite claims. If the evidence is insufficient, say what is missing.\n\n"
        f"Question: {question}\n\n"
        f"Evidence:\n{evidence or 'No relevant evidence found.'}"
    )
