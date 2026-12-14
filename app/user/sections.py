from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .start import check_is_admin, restore_start_screen

router = Router()


@router.callback_query(F.data.in_({"back_to_main_menu", "open_main_menu"}))
async def back_to_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    """Return to the start screen from any section or the admin panel."""
    await state.clear()
    if callback.message is None or callback.from_user is None:
        await callback.answer()
        return

    is_admin = await check_is_admin(callback.from_user.id)
    await restore_start_screen(callback.message, is_admin=is_admin)
    await callback.answer()
