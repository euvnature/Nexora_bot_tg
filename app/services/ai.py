from __future__ import annotations

import asyncio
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
    """Raised when the AI service cannot produce an answer."""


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
            raise AIClientError("AI_API_KEY is not configured.")

        messages: list[dict[str, str]] = [
            {"role": "system", "content": AI_SYSTEM_PROMPT},
        ]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": prompt})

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
                        logger.warning(
                            "AI API error %s: %s",
                            response.status,
                            raw[:500],
                        )
                        raise AIClientError(
                            f"AI service returned HTTP {response.status}."
                        )
        except AIClientError:
            raise
        except asyncio.TimeoutError as exc:
            logger.warning("AI request timed out after %s seconds.", AI_TIMEOUT)
            raise AIClientError("AI request timed out.") from exc
        except aiohttp.ClientError as exc:
            logger.warning("AI request failed: %s", exc)
            raise AIClientError("AI service is unavailable.") from exc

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
