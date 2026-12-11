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


def get_main_menu_markup() -> InlineKeyboardMarkup:
    """Create inline keyboard for NEXORA feature sections."""
    builder = InlineKeyboardBuilder()
    for text, callback in (
        ('📊 Криптоінформація', 'section_crypto'),
        ('📡 Торгові сигнали', 'section_signals'),
        ('🤖 AI-асистент · Платно', 'section_ai_assistant'),
        ('📅 Економічний календар · Платно', 'section_econ_calendar'),
    ):
        builder.button(text=text, callback_data=callback)
    builder.adjust(2, 2)
    return builder.as_markup()


async def get_user_markup(user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='🧭 Головне меню', callback_data='open_main_menu')
    if await admins.is_admin(user_id):
        builder.button(text='⚙ Адмін-меню', callback_data='admin_menu')
    builder.adjust(1)
    return builder.as_markup()
