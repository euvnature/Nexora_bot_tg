from ..database import UsersControl
from ..settings import Settings
from ..keyboards import get_user_markup
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router()

users = UsersControl()


@router.message(CommandStart())
async def start(message: Message):
    """Handle the /start command.

    Registers a new user in the database if not exists and
    sends the configured start message.

    Args:
        message: Incoming Telegram message.
    """
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name
    last_name = message.from_user.last_name
    lang_code = message.from_user.language_code

    settings = Settings()

    if not users.is_exists(user_id):
        users.add_user(
            user_id,
            username,
            first_name,
            last_name,
            lang_code
        )

    text = settings.get('start_text')
    await message.answer(
        text,
        parse_mode='HTML',
        reply_markup=get_user_markup(user_id)
    )
