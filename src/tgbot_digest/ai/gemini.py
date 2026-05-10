from __future__ import annotations

import asyncio
from pathlib import Path

from google import genai


class GeminiClient:
    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        embedding_model: str = "gemini-embedding-2",
        embedding_dimensionality: int = 768,
    ) -> None:
        self._client = genai.Client(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model
        self.embedding_dimensionality = embedding_dimensionality

    async def generate_text(self, prompt: str) -> str:
        return await asyncio.to_thread(self._generate_text_sync, prompt)

    async def embed_text(self, text: str) -> list[float]:
        return await asyncio.to_thread(self._embed_text_sync, text)

    async def analyze_media(self, path: Path, prompt: str | None = None) -> str:
        return await asyncio.to_thread(self._analyze_media_sync, path, prompt)

    def _generate_text_sync(self, prompt: str) -> str:
        response = self._client.models.generate_content(model=self.model, contents=prompt)
        return (response.text or "").strip()

    def _embed_text_sync(self, text: str) -> list[float]:
        response = self._client.models.embed_content(
            model=self.embedding_model,
            contents=text,
            config={"output_dimensionality": self.embedding_dimensionality},
        )
        if not response.embeddings:
            return []
        return list(response.embeddings[0].values)

    def _analyze_media_sync(self, path: Path, prompt: str | None) -> str:
        uploaded = self._client.files.upload(file=path)
        try:
            default_prompt = (
                "Extract useful business-relevant information from this Telegram media. "
                "For audio or video, transcribe speech. For images, describe text, objects, "
                "charts, decisions, and requests. Respond in Russian."
            )
            response = self._client.models.generate_content(
                model=self.model,
                contents=[prompt or default_prompt, uploaded],
            )
            return (response.text or "").strip()
        finally:
            if uploaded.name:
                self._client.files.delete(name=uploaded.name)
