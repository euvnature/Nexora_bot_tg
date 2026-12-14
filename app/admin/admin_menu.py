from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.database import AdminsControl
from app.keyboards import get_admin_menu

router = Router()
admins = AdminsControl()


@router.callback_query(lambda callback: callback.data == "admin_menu")
async def admin_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.from_user is None:
        return

    user_id = callback.from_user.id
    if not await admins.is_admin(user_id):
        await callback.answer("⚠ Наразі у вас немає доступу до цієї функції.", show_alert=True)
        return

    if callback.message is not None:
        await callback.message.edit_text(
            "<b>⚙️ Адмін-меню</b>\nОберіть дію, яку бажаєте виконати:",
            reply_markup=get_admin_menu(),
            parse_mode="HTML",
        )
    await callback.answer()