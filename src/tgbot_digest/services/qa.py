from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from tgbot_digest.ai.gemini import GeminiClient
from tgbot_digest.db.repositories import MessageRepository
from tgbot_digest.services.citations import render_citations
from tgbot_digest.services.retrieval import RetrievedChunk, build_answer_prompt


class QAService:
    def __init__(self, ai: GeminiClient, *, retrieval_limit: int) -> None:
        self.ai = ai
        self.retrieval_limit = retrieval_limit

    async def answer(self, session: AsyncSession, question: str) -> str:
        embedding = await self.ai.embed_text(f"task: question answering | query: {question}")
        rows = await MessageRepository(session).search_chunks(
            question, embedding, self.retrieval_limit
        )
        chunks = [
            RetrievedChunk(
                source_title=source.title,
                message_id=message.telegram_message_id,
                sent_at=message.sent_at,
                content=chunk.content,
                permalink=message.permalink,
            )
            for chunk, message, source in rows
        ]
        prompt = build_answer_prompt(question, chunks)
        answer = await self.ai.generate_text(prompt)
        citations = render_citations([chunk.citation for chunk in chunks])
        return f"{answer}\n\nSources:\n{citations}" if citations else answer
