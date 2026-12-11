import os

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl, UsersControl

router = Router()
users = UsersControl()
admins = AdminsControl()


class BroadcastState(StatesGroup):
    text = State()
    photo = State()
    button_text = State()
    button_url = State()


def keyboard(*buttons: tuple[str, str]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for text, callback in buttons:
        builder.button(text=text, callback_data=callback)
    builder.adjust(1)
    return builder.as_markup()


def url_keyboard(text: str, url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=text, url=url)
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    return keyboard(("❌ Скасувати", "cancel"))


async def show_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    markup = (
        url_keyboard(data["button_text"], data["button_url"])
        if data.get("button")
        else None
    )
    if data.get("photo"):
        await message.answer_photo(
            FSInputFile(data["photo"]),
            caption=data["text"],
            parse_mode="HTML",
            reply_markup=markup,
        )
    else:
        await message.answer(data["text"], parse_mode="HTML", reply_markup=markup)
    total_count, _, _, _ = await users.get_users_for_stat()
    await message.answer(
        f"📬 Відправити розсилку приблизно {total_count} користувачам?",
        reply_markup=keyboard(("Так", "send_broadcast_yes"), ("Ні", "cancel")),
    )


@router.callback_query(F.data == "newspaper")
async def start_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer("❌ Ви не є адміністратором")
        return
    await state.clear()
    await state.set_state(BroadcastState.text)
    if callback.message is not None:
        await callback.message.delete()
        await callback.message.answer("✏️ Введіть текст розсилки:", reply_markup=cancel_keyboard())
    await callback.answer()


@router.message(BroadcastState.text)
async def receive_text(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("Надішліть текстове повідомлення.", reply_markup=cancel_keyboard())
        return
    await state.update_data(text=message.html_text)
    await state.set_state(BroadcastState.photo)
    await message.answer("📸 Надішліть фото або введіть `-` для пропуску.", reply_markup=cancel_keyboard())


@router.message(BroadcastState.photo)
async def receive_photo(message: Message, state: FSMContext) -> None:
    if message.text == "-":
        await state.update_data(photo=None)
    elif message.photo and message.bot is not None:
        os.makedirs("app/img", exist_ok=True)
        path = "app/img/newspaper.jpg"
        await message.bot.download(message.photo[-1], destination=path)
        await state.update_data(photo=path)
    else:
        await message.answer("Надішліть фото або `-`.", reply_markup=cancel_keyboard())
        return
    await message.answer(
        "🔘 Додати кнопку до повідомлення?",
        reply_markup=keyboard(("Так", "add_button_yes"), ("Ні", "add_button_no")),
    )


@router.callback_query(F.data == "add_button_yes")
async def add_button_yes(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BroadcastState.button_text)
    if callback.message is not None:
        await callback.message.answer("📝 Введіть текст кнопки:", reply_markup=cancel_keyboard())
    await callback.answer()


@router.callback_query(F.data == "add_button_no")
async def add_button_no(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(button=False)
    if callback.message is not None:
        await show_preview(callback.message, state)
    await callback.answer()


@router.message(BroadcastState.button_text)
async def receive_button_text(message: Message, state: FSMContext) -> None:
    await state.update_data(button_text=message.text)
    await state.set_state(BroadcastState.button_url)
    await message.answer("🔗 Введіть посилання:", reply_markup=cancel_keyboard())


@router.message(BroadcastState.button_url)
async def receive_button_url(message: Message, state: FSMContext) -> None:
    await state.update_data(button=True, button_url=message.text)
    await show_preview(message, state)


@router.callback_query(F.data == "send_broadcast_yes")
async def send_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    success = failed = 0
    markup = (
        url_keyboard(data["button_text"], data["button_url"])
        if data.get("button")
        else None
    )
    _, all_users, _, _ = await users.get_users_for_stat()
    for user_id, *_ in all_users:
        try:
            if callback.bot is None:
                failed += 1
                continue
            if data.get("photo"):
                await callback.bot.send_photo(
                    user_id,
                    FSInputFile(data["photo"]),
                    caption=data["text"],
                    parse_mode="HTML",
                    reply_markup=markup,
                )
            else:
                await callback.bot.send_message(
                    user_id,
                    data["text"],
                    parse_mode="HTML",
                    reply_markup=markup,
                )
            success += 1
        except Exception:
            failed += 1
    await state.clear()
    if callback.message is not None:
        await callback.message.answer(f"Готово!\n\n📨 Успішно: {success}\n⚠️ Помилки: {failed}")
    await callback.answer()


@router.callback_query(F.data == "cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message is not None:
        await callback.message.delete()
    await callback.answer("Дію скасовано")