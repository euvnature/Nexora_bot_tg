from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl, UsersControl
from app.utils import safe_edit_message

router = Router()
users = UsersControl()
admins = AdminsControl()

MAX_USER_BUTTONS = 50


def safe(value) -> str:
    return escape(str(value)) if value else "Невідомо"


@router.callback_query(F.data == "view_stats")
async def view_stats(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer()
        return
    count, all_users, week, month = await users.get_users_for_stat()
    text = (
        f"<b>📊 Статистика користувачів бота</b>\n\n"
        f"👥 Загальна кількість користувачів: <b>{count}</b>\n\n"
        f"🗓️ За останній тиждень: {week}\n🗓️ За останній місяць: {month}\n\n"
        "<b>Список користувачів:</b>"
    )
    if len(all_users) > MAX_USER_BUTTONS:
        text += (
            f"\n<i>Показано перші {MAX_USER_BUTTONS} з {len(all_users)}. "
            "Для пошуку конкретного користувача скористайся посиланням "
            "або зменш базу.</i>"
        )
    builder = InlineKeyboardBuilder()
    for user_id, first_name, reg_date in all_users[:MAX_USER_BUTTONS]:
        builder.button(
            text=f"{safe(first_name)} • {safe(reg_date)}",
            callback_data=f"show_full_info|{user_id}",
        )
    builder.button(text="🔙 Повернутись", callback_data="admin_menu")
    builder.adjust(1)
    if callback.message is not None:
        await safe_edit_message(
            callback.message, text, builder.as_markup(), parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(F.data.startswith("show_full_info|"))
async def show_full_info(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer()
        return
    raw_id = (callback.data or "").split("|", 1)[1]
    if not raw_id.isdigit() or int(raw_id) > 2**63 - 1:
        await callback.answer("❌ Некоректний ID користувача", show_alert=True)
        return
    user_info = await users.get_user_for_stat(int(raw_id))
    if not user_info:
        await callback.answer("❌ Користувач не знайдений")
        return
    user_id, username, first_name, last_name, reg_date, lang_code = user_info
    text = (
        "<b>👤 Повна інформація про користувача</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n👤 Username: @{safe(username)}\n"
        f"📝 Ім'я: <code>{safe(first_name)}</code>\n📛 Прізвище: <code>{safe(last_name)}</code>\n"
        f"🗓️ Дата реєстрації: <code>{safe(reg_date)}</code>\n🌐 Мова: <code>{safe(lang_code)}</code>"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Повернутись", callback_data="view_stats")
    if callback.message is not None:
        await safe_edit_message(
            callback.message, text, builder.as_markup(), parse_mode="HTML"
        )
    await callback.answer()
