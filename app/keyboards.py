from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .database import AdminsControl

admins = AdminsControl()


def get_admin_menu() -> InlineKeyboardMarkup:
    """Create inline keyboard markup for the admin menu.

    Returns:
        InlineKeyboardMarkup: Configured inline keyboard with
        admin control buttons.
    """
    builder = InlineKeyboardBuilder()
    for text, callback in (
        ('🛠 Управління адмінами', 'admins_control'),
        ('💬 Розсилка', 'newspaper'),
        ('📊 Статистика користувачів', 'view_stats'),
        ('📝 Змінити стартовий текст', 'change_value|start_text'),
        ('🔙 Повернутись', 'back_to_main_menu'),
    ):
        builder.button(text=text, callback_data=callback)
    builder.adjust(1)
    return builder.as_markup()


async def get_user_markup(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if await admins.is_admin(user_id):
        builder.button(text='⚙ Адмін-меню', callback_data='admin_menu')
    return builder.as_markup()