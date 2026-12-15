from __future__ import annotations

import asyncio
import base64
import json
import logging
from typing import Any

import aiohttp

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
    """An AI provider error with a safe message suitable for bot users."""

    def __init__(self, message: str, user_message: str | None = None) -> None:
        super().__init__(message)
        self.user_message = user_message or (
            "⚠️ NEXORA AI тимчасово не може відповісти. Спробуй ще раз пізніше."
        )


def _extract_content(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""

    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        return ""

    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        return "".join(parts)
    return ""


class AIClient:
    """Small OpenAI-compatible chat client."""

    @property
    def is_configured(self) -> bool:
        return bool(AI_API_KEY and AI_BASE_URL and AI_MODEL)

    async def ask(
        self,
        prompt: str,
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Send a chat request and return the assistant's answer."""
        if not self.is_configured:
            raise AIClientError(
                "AI_API_KEY is not configured.",
                "⚙️ NEXORA AI ще не підключено. Адміністратор має налаштувати "
                "AI_API_KEY у файлі .env.",
            )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": AI_SYSTEM_PROMPT},
        ]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": prompt})
        return await self._complete(messages)

    async def ask_image(
        self,
        prompt: str,
        image: bytes,
        mime_type: str = "image/jpeg",
        history: list[dict[str, str]] | None = None,
    ) -> str:
        """Ask a vision-capable OpenAI-compatible model about an image."""
        if not self.is_configured:
            raise AIClientError(
                "AI_API_KEY is not configured.",
                "⚙️ NEXORA AI ще не підключено. Адміністратор має налаштувати "
                "AI_API_KEY у файлі .env.",
            )

        image_data = base64.b64encode(image).decode("ascii")
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": AI_SYSTEM_PROMPT},
        ]
        if history:
            messages.extend(history)
        messages.append({
            "role": "user",
            "content": [
                {"type": "text", "text": prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{image_data}"},
                },
            ],
        })
        return await self._complete(messages, is_image=True)

    async def _complete(
        self, messages: list[dict[str, Any]], *, is_image: bool = False
    ) -> str:

        payload = {
            "model": AI_MODEL,
            "messages": messages,
            "temperature": 0.4,
            "max_tokens": AI_MAX_TOKENS,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {AI_API_KEY}",
            "Content-Type": "application/json",
        }
        endpoint = (
            AI_BASE_URL
            if AI_BASE_URL.endswith("/chat/completions")
            else f"{AI_BASE_URL}/chat/completions"
        )

        try:
            timeout = aiohttp.ClientTimeout(total=AI_TIMEOUT)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    endpoint,
                    headers=headers,
                    json=payload,
                ) as response:
                    raw = await response.text()
                    if response.status >= 400:
                        status = response.status
                        logger.warning("AI API returned HTTP %s.", status)
                        if status in (401, 403):
                            user_message = (
                                "⚙️ AI-сервіс відхилив ключ або доступ. "
                                "Адміністратор має перевірити AI_API_KEY."
                            )
                        elif status == 429:
                            user_message = (
                                "⏳ Вичерпано ліміт запитів AI-сервісу. "
                                "Спробуй пізніше або звернись до адміністратора."
                            )
                        elif status == 404:
                            user_message = (
                                "⚙️ Не знайдено модель або API endpoint. "
                                "Адміністратор має перевірити AI_BASE_URL і AI_MODEL."
                            )
                        elif status == 400 and is_image:
                            user_message = (
                                "⚠️ Ця модель не підтримує аналіз зображень або "
                                "відхилила фото. Адміністратор має вибрати vision-модель."
                            )
                        elif status >= 500:
                            user_message = (
                                "⏳ AI-сервіс тимчасово недоступний. "
                                "Спробуй ще раз трохи пізніше."
                            )
                        else:
                            user_message = (
                                "⚙️ AI-сервіс відхилив запит. "
                                "Адміністратор має перевірити налаштування моделі."
                            )
                        detail = ""
                        if status == 400 and is_image:
                            try:
                                error_data = json.loads(raw)
                                detail = str(error_data.get("error", {}).get("message", ""))[:300]
                            except (ValueError, AttributeError):
                                pass
                        raise AIClientError(
                            f"AI service returned HTTP {status}. {detail}", user_message
                        )
        except AIClientError:
            raise
        except asyncio.TimeoutError as exc:
            logger.warning("AI request timed out after %s seconds.", AI_TIMEOUT)
            raise AIClientError(
                "AI request timed out.",
                "⏳ AI-сервіс довго не відповідає. Спробуй ще раз трохи пізніше.",
            ) from exc
        except aiohttp.ClientError as exc:
            logger.warning("AI request failed: %s", exc)
            raise AIClientError(
                "AI service is unavailable.",
                "⚠️ Не вдалося з’єднатися з AI-сервісом. Спробуй пізніше.",
            ) from exc

        try:
            data = json.loads(raw)
        except ValueError as exc:
            logger.warning("AI returned invalid JSON: %s", raw[:300])
            raise AIClientError("AI returned an invalid response.") from exc

        content = _extract_content(data).strip()
        if not content:
            logger.warning("AI returned an empty answer.")
            raise AIClientError("AI returned an empty answer.")
        return content
