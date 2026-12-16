from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter, TelegramServerError
from aiogram.types import ErrorEvent
from aiogram.utils.backoff import BackoffConfig

from app import create_root_router
from app.database.configurator import (
    enable_sqlite_wal,
    engine_admins,
    engine_users,
)
from app.database.models import BaseAdmins, BaseUsers
from app.services.ai import ai_client
from app.services.http import http_client
from app.telegram_session import ProxyAwareTelegramSession
from config import LOG_LEVEL, TOKEN

logger = logging.getLogger(__name__)


async def init_databases() -> None:
    """Create missing SQLite tables without dropping or migrating user data."""
    await enable_sqlite_wal(engine_users)
    await enable_sqlite_wal(engine_admins)
    async with engine_users.begin() as connection:
        await connection.run_sync(BaseUsers.metadata.create_all)
    async with engine_admins.begin() as connection:
        await connection.run_sync(BaseAdmins.metadata.create_all)
    logger.info("SQLite databases are ready.")


async def dispose_databases() -> None:
    await engine_users.dispose()
    await engine_admins.dispose()


async def _connect_telegram(bot: Bot, attempts: int = 5):
    """Retry only startup getMe failures; polling itself has aiogram backoff."""
    for attempt in range(1, attempts + 1):
        try:
            return await bot.get_me()
        except (TelegramNetworkError, TelegramServerError, TelegramRetryAfter) as exc:
            if attempt == attempts:
                logger.error(
                    "Telegram startup connection failed after %d attempts (%s).",
                    attempts,
                    type(exc).__name__,
                )
                raise RuntimeError("Telegram API is unavailable at startup.") from None
            delay = min(8.0, 0.5 * (2 ** (attempt - 1)))
            logger.warning(
                "Telegram startup request failed (%s); retry %d/%d in %.1fs.",
                type(exc).__name__,
                attempt,
                attempts - 1,
                delay,
            )
            await asyncio.sleep(delay)
    raise RuntimeError("Telegram startup retries exhausted.")


async def main() -> None:
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Add it to .env before startup.")

    bot: Bot | None = None
    try:
        await http_client.start()
        await init_databases()
        bot = Bot(token=TOKEN, session=ProxyAwareTelegramSession())
        dispatcher = Dispatcher()
        dispatcher.include_router(create_root_router())

        async def log_update_error(event: ErrorEvent) -> bool:
            logger.error(
                "Telegram update %s failed in a handler (%s).",
                event.update.update_id,
                type(event.exception).__name__,
            )
            return True

        dispatcher.errors.register(log_update_error)

        bot_info = await _connect_telegram(bot)
        logger.info("Telegram connected: @%s.", bot_info.username)
        logger.info(
            "AI provider configuration: %s.",
            "enabled" if ai_client.is_configured else "not configured",
        )

        await dispatcher.start_polling(
            bot,
            polling_timeout=30,
            close_bot_session=False,
            backoff_config=BackoffConfig(
                min_delay=1.0,
                max_delay=30.0,
                factor=2.0,
                jitter=0.2,
            ),
        )
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.exception("NEXORA stopped after an unrecoverable startup/runtime error.")
        raise
    finally:
        logger.info("Stopping NEXORA and closing network/database resources.")
        if bot is not None:
            try:
                await bot.session.close()
            except Exception:
                logger.exception("Could not close Telegram HTTP session cleanly.")
        try:
            await http_client.close()
        except Exception:
            logger.exception("Could not close shared HTTP session cleanly.")
        try:
            await dispose_databases()
        except Exception:
            logger.exception("Could not close SQLite engines cleanly.")


if __name__ == "__main__":
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("NEXORA stopped by keyboard interrupt.")
