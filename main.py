import asyncio
import logging

from aiogram import Bot, Dispatcher

from app import routers
from app.database.configurator import engine_admins, engine_users
from app.database.models import BaseAdmins, BaseUsers
from config import TOKEN


async def init_databases() -> None:
    """Create database tables for users and admins databases if absent."""
    async with engine_users.begin() as conn:
        await conn.run_sync(BaseUsers.metadata.create_all)

    async with engine_admins.begin() as conn:
        await conn.run_sync(BaseAdmins.metadata.create_all)


async def dispose_databases() -> None:
    """Dispose async database engines cleanly."""
    await engine_users.dispose()
    await engine_admins.dispose()


async def main() -> None:
    await init_databases()

    bot = Bot(token=TOKEN)
    dispatcher = Dispatcher()

    dispatcher.include_router(routers)

    try:
        bot_info = await bot.get_me()
        logging.info("Bot is running: @%s", bot_info.username)

        await dispatcher.start_polling(bot)

    finally:
        await bot.session.close()
        await dispose_databases()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    asyncio.run(main())