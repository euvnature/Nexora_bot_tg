from aiogram import F, Router
from aiogram.types import CallbackQuery

from ..keyboards import get_main_menu_markup, get_user_markup

router = Router()


async def has_paid_access(user_id: int) -> bool:
    """Check whether the user has active access to paid sections.

    Placeholder for future subscription/balance verification in DB.
    """
    return False


@router.callback_query(F.data == "open_main_menu")
async def open_main_menu(callback: CallbackQuery) -> None:
    """Show the main NEXORA sections menu."""
    if callback.message is None:
        return
    await callback.message.edit_text(
        "<b>Головне меню NEXORA</b>\n\nОберіть потрібний розділ:",
        parse_mode="HTML",
        reply_markup=get_main_menu_markup(),
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_main_menu")
async def back_to_main_menu(callback: CallbackQuery) -> None:
    """Return to the start/user menu."""
    if callback.message is None or callback.from_user is None:
        return
    await callback.message.edit_text(
        "<b>NEXORA</b>\n\nСкористайтеся меню нижче:",
        parse_mode="HTML",
        reply_markup=await get_user_markup(callback.from_user.id),
    )
    await callback.answer()


@router.callback_query(F.data == "section_crypto")
async def section_crypto(callback: CallbackQuery) -> None:
    """Open cryptocurrency information section."""
    if callback.message is None:
        return
    await callback.message.edit_text(
        "<b>📊 Криптоінформація</b>\n\nРозділ у розробці. Тут з'являться курси, метрики та огляди ринку.",
        parse_mode="HTML",
        reply_markup=get_main_menu_markup(),
    )
    await callback.answer()


@router.callback_query(F.data == "section_signals")
async def section_signals(callback: CallbackQuery) -> None:
    """Open trading signals section."""
    if callback.message is None:
        return
    await callback.message.edit_text(
        "<b>📡 Торгові сигнали</b>\n\nРозділ у розробці. Тут публікуватимуться торгові сигнали та рівні.",
        parse_mode="HTML",
        reply_markup=get_main_menu_markup(),
    )
    await callback.answer()


@router.callback_query(F.data == "section_ai_assistant")
async def section_ai_assistant(callback: CallbackQuery) -> None:
    """Handle paid AI assistant section with access check."""
    if callback.message is None or callback.from_user is None:
        return
    if not await has_paid_access(callback.from_user.id):
        await callback.message.edit_text(
            "<b>🤖 AI-асистент</b>\n\n"
            "Це <b>платна послуга</b>. Для доступу потрібен активний тариф або підписка.",
            parse_mode="HTML",
            reply_markup=get_main_menu_markup(),
        )
        await callback.answer("Потрібен платний доступ", show_alert=False)
        return

    await callback.message.edit_text(
        "<b>🤖 AI-асистент</b>\n\nАсистент готовий до роботи.",
        parse_mode="HTML",
        reply_markup=get_main_menu_markup(),
    )
    await callback.answer()


@router.callback_query(F.data == "section_econ_calendar")
async def section_econ_calendar(callback: CallbackQuery) -> None:
    """Handle paid economic calendar section with access check."""
    if callback.message is None or callback.from_user is None:
        return
    if not await has_paid_access(callback.from_user.id):
        await callback.message.edit_text(
            "<b>📅 Економічний календар</b>\n\n"
            "Це <b>платна послуга</b>. Для перегляду подій потрібен активний доступ.",
            parse_mode="HTML",
            reply_markup=get_main_menu_markup(),
        )
        await callback.answer("Потрібен платний доступ", show_alert=False)
        return

    await callback.message.edit_text(
        "<b>📅 Економічний календар</b>\n\nКалендар подій активний.",
        parse_mode="HTML",
        reply_markup=get_main_menu_markup(),
    )
    await callback.answer()
