from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl
from app.settings import Settings

router = Router()
admins = AdminsControl()


class ChangeValueState(StatesGroup):
    waiting_for_value = State()


def cancel_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Скасувати зміну", callback_data="cancel_cv")
    return builder.as_markup()


@router.callback_query(F.data.startswith("change_value|"))
async def change_values(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.clear()
    key = (callback.data or "").split("|", 1)[1]
    await state.update_data(key=key)
    await state.set_state(ChangeValueState.waiting_for_value)
    if callback.message is not None:
        await callback.message.edit_text(
            "📝 <b>Надішліть новий текст</b>, який буде показано при команді <code>/start</code>:",
            parse_mode="HTML",
            reply_markup=cancel_keyboard(),
        )
    await callback.answer()


@router.message(ChangeValueState.waiting_for_value)
async def change_value_final(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not await admins.is_admin(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    key = data.get("key")
    if not key:
        await state.clear()
        await message.answer(
            "⚠️ Не вдалося визначити налаштування. Спробуйте ще раз.",
        )
        return

    Settings().set(key, (message.text or "").strip())
    await state.clear()
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Повернутись до адмін-меню", callback_data="admin_menu")
    await message.answer(
        "✅ <b>Зміни успішно збережено!</b>",
        parse_mode="HTML",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(F.data == "cancel_cv")
async def cancel_cv(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message is not None:
        await callback.message.delete()
    await callback.answer("❎ Зміну скасовано.", show_alert=True)