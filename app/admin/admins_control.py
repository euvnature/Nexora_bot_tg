from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl
from app.utils import safe_edit_message

router = Router()
admins = AdminsControl()


class AddAdminState(StatesGroup):
    waiting_for_id = State()


def back_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Повернутись", callback_data="admin_menu")
    return builder.as_markup()


def cancel_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Скасувати", callback_data="admin_menu")
    return builder.as_markup()


@router.callback_query(F.data == "admins_control")
async def admins_control(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer("⚠️ У вас немає доступу до цієї функції.", show_alert=True)
        return
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Додати адміністратора", callback_data="c_admins|add")
    builder.button(text="➖ Видалити адміністратора", callback_data="c_admins|del")
    builder.button(text="🔙 Повернутись", callback_data="admin_menu")
    builder.adjust(1)
    if callback.message is not None:
        await safe_edit_message(
            callback.message,
            "<b>⚙️ Управління адміністраторами</b>\nОберіть дію, яку бажаєте виконати:",
            builder.as_markup(),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("c_admins|"))
async def actions_control(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer("⚠️ У вас немає доступу до цієї функції.", show_alert=True)
        return
    await state.clear()
    action = (callback.data or "").split("|", 1)[1]
    if action == "add":
        await state.set_state(AddAdminState.waiting_for_id)
        if callback.message is not None:
            await safe_edit_message(
                callback.message,
                "🆔 Введіть <b>ID нового адміністратора</b>:",
                cancel_keyboard(),
                parse_mode="HTML",
            )
    elif action == "del":
        all_admins = await admins.get_admins()
        if not all_admins:
            await callback.answer("⚠️ Наразі немає доданих адміністраторів.", show_alert=True)
            return
        builder = InlineKeyboardBuilder()
        for admin_id in all_admins:
            builder.button(text=f"🆔 {admin_id}", callback_data=f"delete_admin|{admin_id}")
        builder.button(text="🔙 Повернутись", callback_data="admin_menu")
        builder.adjust(1)
        if callback.message is not None:
            await safe_edit_message(
                callback.message,
                "<b>Оберіть адміністратора, якого бажаєте видалити:</b>",
                builder.as_markup(),
                parse_mode="HTML",
            )
    else:
        await callback.answer("⚠️ Невідома дія.", show_alert=True)
        return
    await callback.answer()


@router.message(AddAdminState.waiting_for_id)
async def get_admin_for_add(message: Message, state: FSMContext) -> None:
    if message.from_user is None or not await admins.is_admin(message.from_user.id):
        await state.clear()
        return
    value = (message.text or "").strip()
    if not value.isdigit() or int(value) > 2**63 - 1:
        await message.answer("⚠️ ID повинен бути числом. Спробуйте ще раз:", reply_markup=cancel_keyboard())
        return
    new_admin_id = int(value)
    added = await admins.add_admin(new_admin_id, "external")
    await state.clear()
    await message.answer(
        (
            f"✅ Адміністратора з ID <code>{new_admin_id}</code> додано успішно."
            if added
            else f"⚠️ Адміністратор з ID <code>{new_admin_id}</code> вже існує або сталася помилка."
        ),
        parse_mode="HTML",
        reply_markup=back_keyboard(),
    )


@router.callback_query(F.data.startswith("delete_admin|"))
async def delete_admin(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer("⚠️ У вас немає доступу до цієї функції.", show_alert=True)
        return
    raw_id = (callback.data or "").split("|", 1)[1]
    if not raw_id.isdigit() or int(raw_id) > 2**63 - 1:
        await callback.answer("⚠️ Некоректний ID адміністратора.", show_alert=True)
        return
    admin_id = int(raw_id)
    if admin_id == callback.from_user.id:
        await callback.answer(
            "⚠️ Не можна видалити самого себе.",
            show_alert=True,
        )
        return

    deleted = await admins.del_admin(admin_id)
    builder = InlineKeyboardBuilder()
    for current_admin in await admins.get_admins():
        builder.button(text=f"🆔 {current_admin}", callback_data=f"delete_admin|{current_admin}")
    builder.button(text="🔙 Повернутись", callback_data="admin_menu")
    builder.adjust(1)
    if deleted:
        await callback.answer(
            f"✅ Адміністратора {admin_id} видалено успішно.",
            show_alert=True,
        )
    else:
        await callback.answer(
            f"⚠️ Адміністратора {admin_id} не знайдено.",
            show_alert=True,
        )
    if callback.message is not None:
        await callback.message.edit_reply_markup(reply_markup=builder.as_markup())
