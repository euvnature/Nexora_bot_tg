import asyncio
import logging

from aiogram import Bot, Dispatcher

from app import routers
from config import TOKEN


async def main() -> None:
    bot = Bot(token=TOKEN)
    dispatcher = Dispatcher()

    dispatcher.include_router(routers)

    try:
        bot_info = await bot.get_me()
        logging.info("Bot is running: @%s", bot_info.username)

        await dispatcher.start_polling(bot)

    finally:
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    asyncio.run(main())
