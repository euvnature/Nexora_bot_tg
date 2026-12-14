from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def _keyboard(*buttons: tuple[str, str]) -> InlineKeyboardMarkup:
    """Build a one-column inline keyboard from (text, callback_data) pairs."""
    builder = InlineKeyboardBuilder()
    for text, callback_data in buttons:
        builder.button(text=text, callback_data=callback_data)
    builder.adjust(1)
    return builder.as_markup()


def get_start_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    """Create the main NEXORA keyboard shown on /start."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🤖 NEXORA AI", callback_data="nav_nexora_ai")
    builder.button(text="📰 Економічні новини", callback_data="nav_economic_news")
    if is_admin:
        builder.button(text="🛡 Адмін-панель", callback_data="open_admin_panel")
    builder.adjust(1)
    return builder.as_markup()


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
        ('🔙 Головне меню', 'back_to_main_menu'),
    ):
        builder.button(text=text, callback_data=callback)
    builder.adjust(1)
    return builder.as_markup()


def get_ai_menu() -> InlineKeyboardMarkup:
    """Keyboard for the NEXORA AI dialog."""
    return _keyboard(
        ("🧹 Очистити діалог", "ai_clear"),
        ("🔙 Назад в меню", "back_to_main_menu"),
    )


def get_news_menu(category: str = "macro") -> InlineKeyboardMarkup:
    """Keyboard for the Economic News section."""
    builder = InlineKeyboardBuilder()
    macro_label = "🌍 Макро ✓" if category != "crypto" else "🌍 Макро"
    crypto_label = "₿ Крипто ✓" if category == "crypto" else "₿ Крипто"
    builder.button(text=macro_label, callback_data="news_category|macro")
    builder.button(text=crypto_label, callback_data="news_category|crypto")
    builder.button(
        text="🤖 AI-аналіз впливу на ринок",
        callback_data="news_market_analysis",
    )
    builder.button(text="🔄 Оновити", callback_data="news_refresh")
    builder.button(text="🔙 Головне меню", callback_data="back_to_main_menu")
    builder.adjust(2, 1, 2)
    return builder.as_markup()
