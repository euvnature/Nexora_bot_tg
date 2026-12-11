from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from ..database import UsersControl
from ..keyboards import get_user_markup
from ..settings import Settings

router = Router()

users = UsersControl()


@router.message(CommandStart())
async def start(message: Message) -> None:
    """Handle the /start command.

    Registers a new user in the database if not exists and
    sends the configured start message.

    Args:
        message: Incoming Telegram message.
    """
    if message.from_user is None:
        return

    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    lang_code = message.from_user.language_code

    settings = Settings()

    await users.add_user(
        user_id,
        username,
        first_name,
        last_name,
        lang_code,
    )

    text = settings.get("start_text")
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=await get_user_markup(user_id),
    )