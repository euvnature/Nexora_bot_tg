from __future__ import annotations

import base64
import json
import logging
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from app.services.http import (
    HTTPClient,
    HTTPResponseTooLarge,
    HTTPTransportError,
    http_client,
)
from config import (
    AI_API_KEY,
    AI_BASE_URL,
    AI_MAX_TOKENS,
    AI_MODEL,
    AI_SYSTEM_PROMPT,
    AI_TIMEOUT,
)

logger = logging.getLogger(__name__)


class AIClientError(RuntimeError):
    """Provider error with a safe user-facing message."""

    def __init__(self, message: str, user_message: str | None = None) -> None:
        super().__init__(message)
        self.user_message = user_message or (
            "⚠️ NEXORA AI тимчасово не може відповісти. Спробуй ще раз пізніше."
        )


def _extract_content(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    message = first.get("message") if isinstance(first, dict) else None
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part["text"]
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def _endpoint(base_url: str) -> str:
    parsed = urlsplit(base_url.strip())
    path = parsed.path.rstrip("/")
    if not path.endswith("/chat/completions"):
        path = f"{path}/chat/completions"
    return urlunsplit((parsed.scheme, parsed.netloc, path, parsed.query, ""))


class AIClient:
    """OpenAI-compatible asynchronous client backed by the shared HTTP session."""

    def __init__(
        self,
        transport: HTTPClient | None = None,
        *,
        api_key: str = AI_API_KEY,
        base_url: str = AI_BASE_URL,
        model: str = AI_MODEL,
        system_prompt: str = AI_SYSTEM_PROMPT,
        timeout: int = AI_TIMEOUT,
        max_tokens: int = AI_MAX_TOKENS,
    ) -> None:
        self.transport = transport or http_client
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.system_prompt = system_prompt
        self.timeout = timeout
        self.max_tokens = max_tokens

    @property
    def is_configured(self) -> bool:
        try:
            parsed = urlsplit(self.base_url)
        except ValueError:
            return False
        return bool(
            self.api_key
            and self.model
            and parsed.scheme in {"http", "https"}
            and parsed.hostname
        )

    async def ask(
        self,
        prompt: str,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        if not self.is_configured:
            raise AIClientError(
                "AI provider is not configured.",
                "⚙️ NEXORA AI ще не підключено. Адміністратор має налаштувати "
                "AI_API_KEY, AI_BASE_URL та AI_MODEL у .env.",
            )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *(history or []),
            {"role": "user", "content": prompt},
        ]
        return await self._complete(messages)

    async def ask_image(
        self,
        prompt: str,
        image: bytes,
        mime_type: str = "image/jpeg",
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        if not image:
            raise AIClientError("Image payload is empty.", "⚠️ Фото порожнє.")
        if mime_type not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
            raise AIClientError("Unsupported image type.", "⚠️ Формат фото не підтримується.")
        if not self.is_configured:
            raise AIClientError(
                "AI provider is not configured.",
                "⚙️ NEXORA AI ще не підключено. Адміністратор має налаштувати "
                "AI_API_KEY, AI_BASE_URL та AI_MODEL у .env.",
            )

        data_url = f"data:{mime_type};base64,{base64.b64encode(image).decode('ascii')}"
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *(history or []),
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ]
        return await self._complete(messages, is_image=True)

    async def _complete(
        self,
        messages: list[dict[str, Any]],
        *,
        is_image: bool = False,
    ) -> str:
        if not self.is_configured:
            raise AIClientError(
                "AI provider is not configured.",
                "⚙️ NEXORA AI ще не підключено. Перевір налаштування AI у .env.",
            )

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.4,
            "max_tokens": self.max_tokens,
            "stream": False,
        }
        try:
            response = await self.transport.request_bytes(
                "POST",
                _endpoint(self.base_url),
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
                max_bytes=2_000_000,
            )
        except HTTPTransportError as exc:
            logger.warning("AI API transport failure (%s).", exc.reason)
            raise AIClientError(
                "AI provider transport failure.",
                "⚠️ Не вдалося з’єднатися з AI-сервісом. Спробуй пізніше.",
            ) from None
        except HTTPResponseTooLarge:
            logger.warning("AI provider response exceeded the size limit.")
            raise AIClientError("AI response is too large.") from None

        if response.status < 200 or response.status >= 300:
            logger.warning("AI API returned HTTP %s.", response.status)
            raise AIClientError(
                f"AI API returned HTTP {response.status}.",
                self._status_message(response.status, is_image),
            )
        try:
            data = json.loads(response.text)
        except (ValueError, TypeError):
            logger.warning("AI provider returned invalid JSON (HTTP %s).", response.status)
            raise AIClientError("AI provider returned invalid JSON.") from None

        content = _extract_content(data).strip() if isinstance(data, dict) else ""
        if not content:
            logger.warning("AI provider returned an empty answer.")
            raise AIClientError("AI provider returned an empty answer.")
        return content

    @staticmethod
    def _status_message(status: int, is_image: bool) -> str:
        if status in (401, 403):
            return "⚙️ AI-сервіс відхилив ключ або доступ. Адміністратор має перевірити AI_API_KEY."
        if status == 429:
            return "⏳ Вичерпано ліміт запитів AI-сервісу. Спробуй пізніше."
        if status == 404:
            return "⚙️ Не знайдено модель або API endpoint. Перевір AI_BASE_URL і AI_MODEL."
        if status == 400 and is_image:
            return (
                "⚠️ Модель не підтримує зображення або відхилила фото. "
                "Перевір vision-сумісність моделі."
            )
        if status >= 500:
            return "⏳ AI-сервіс тимчасово недоступний. Спробуй трохи пізніше."
        return "⚙️ AI-сервіс відхилив запит. Адміністратор має перевірити налаштування моделі."


ai_client = AIClient()
