from datetime import datetime

from aiogram import Bot, Dispatcher

from app import routers
from config import TOKEN


async def main() -> None:
    bot = Bot(token=TOKEN)
    dispatcher = Dispatcher()
    dispatcher.include_router(routers)
    bot_info = await bot.get_me()
    print(f"Bot is working! ({bot_info.username}) ({datetime.now()})")
    await dispatcher.start_polling(bot)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
