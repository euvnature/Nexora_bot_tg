from __future__ import annotations

import asyncio
import logging
import random
from aiohttp import ClientError, ClientTimeout
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import TelegramMethod

from app.services.http import proxy_for_url

logger = logging.getLogger(__name__)


class ProxyAwareTelegramSession(AiohttpSession):
    """Aiogram transport that applies standard system proxy settings per URL."""

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod,
        timeout: int | None = None,
    ):
        session = await self.create_session()
        url = self.api.api_url(token=bot.token, method=method.__api_method__)
        for attempt in range(1, 4):
            form = self.build_form_data(bot=bot, method=method)
            try:
                async with session.post(
                    url,
                    data=form,
                    timeout=ClientTimeout(
                        total=self.timeout if timeout is None else timeout
                    ),
                    proxy=proxy_for_url(url),
                ) as response:
                    if response.status in {500, 502, 503, 504} and attempt < 3:
                        delay = min(4.0, 0.5 * (2 ** (attempt - 1)))
                        delay = min(4.0, delay * random.uniform(0.8, 1.2))
                        logger.warning(
                            "Telegram API returned HTTP %s; retry %d/2 in %.1fs.",
                            response.status,
                            attempt,
                            delay,
                        )
                        response.release()
                        await asyncio.sleep(delay)
                        continue
                    raw_result = await response.text()
                    return self.check_response(
                        bot=bot,
                        method=method,
                        status_code=response.status,
                        content=raw_result,
                    )
            except asyncio.TimeoutError:
                logger.warning("Telegram API request timed out.")
                raise TelegramNetworkError(
                    method=method,
                    message="Request timed out",
                ) from None
            except ClientError as exc:
                reason = type(exc).__name__
                logger.warning("Telegram API transport error: %s.", reason)
                raise TelegramNetworkError(
                    method=method,
                    message=f"Network error ({reason})",
                ) from None
        raise TelegramNetworkError(method=method, message="Retries exhausted")
