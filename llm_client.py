"""Клиент для работы с OpenAI-совместимым API (Cloud.ru) с автоматическим fallback на Mock."""

from __future__ import annotations

from openai import OpenAI

from config import LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, USE_MOCK


class LLMClient:
    """Обёртка над openai.OpenAI. Если USE_MOCK=True — генерация не вызывается."""

    def __init__(self) -> None:
        self.client: OpenAI | None = None
        self.use_mock = USE_MOCK

        if not self.use_mock and LLM_API_KEY:
            try:
                self.client = OpenAI(
                    api_key=LLM_API_KEY,
                    base_url=LLM_BASE_URL,
                    default_headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
                    },
                )
            except Exception as e:
                print(f"[LLM INIT ERROR] {type(e).__name__}: {e}")
                self.client = None
                self.use_mock = True

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.6,
        max_tokens: int = 1000,
    ) -> str | None:
        """Возвращает текст ответа или None при ошибке/fallback на Mock."""
        if self.use_mock or self.client is None:
            return None

        try:
            response = self.client.chat.completions.create(
                model=LLM_MODEL,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            )
            return response.choices[0].message.content
        except Exception as e:
            body = getattr(getattr(e, "response", None), "text", str(e))
            print(f"[LLM GENERATE ERROR] {type(e).__name__}: {body}")
            return None
