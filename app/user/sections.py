from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.keyboards import get_start_menu
from app.utils import safe_edit_message

from .start import check_is_admin, get_start_text

router = Router()


@router.callback_query(F.data.in_({"back_to_main_menu", "open_main_menu"}))
async def back_to_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """Return to the start screen from any section or the admin panel."""
    await state.clear()
    if callback.message is None or callback.from_user is None:
        await callback.answer()
        return

    is_admin = await check_is_admin(callback.from_user.id)
    await safe_edit_message(
        callback.message,
        get_start_text(),
        get_start_menu(is_admin=is_admin),
    )
    await callback.answer()
