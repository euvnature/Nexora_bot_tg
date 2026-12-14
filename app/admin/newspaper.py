import asyncio
import logging
import os
from uuid import uuid4
from urllib.parse import urlsplit

from aiogram import F, Router
from aiogram.exceptions import TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl, UsersControl
from app.paths import IMG_DIR

logger = logging.getLogger(__name__)

router = Router()
users = UsersControl()
admins = AdminsControl()

BROADCAST_DELAY = 0.05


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


async def _ensure_admin_callback(callback: CallbackQuery) -> bool:
    if callback.from_user is None or not await admins.is_admin(callback.from_user.id):
        await callback.answer("❌ Ви не є адміністратором", show_alert=True)
        return False
    return True


async def _ensure_admin_message(message: Message) -> bool:
    if message.from_user is None or not await admins.is_admin(message.from_user.id):
        return False
    return True


def _remove_photo(path: str | None) -> None:
    if not path:
        return
    try:
        os.remove(path)
    except OSError:
        pass


def _valid_button_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except ValueError:
        return False


async def show_preview(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = data.get("text")
    if not text:
        await message.answer(
            "⚠️ Текст розсилки втрачено. Почніть заново.",
            reply_markup=cancel_keyboard(),
        )
        return

    markup = None
    if data.get("button") and data.get("button_text") and data.get("button_url"):
        markup = url_keyboard(data["button_text"], data["button_url"])

    photo = data.get("photo")
    plain_text_length = data.get("plain_text_length", len(text))
    if photo and plain_text_length > 1024:
        await message.answer(
            "⚠️ Підпис до фото має містити не більше 1024 символів. "
            "Скасуйте розсилку та почніть її з коротшим текстом.",
            reply_markup=cancel_keyboard(),
        )
        return
    if not photo and plain_text_length > 4096:
        await message.answer(
            "⚠️ Текст розсилки перевищує ліміт Telegram у 4096 символів.",
            reply_markup=cancel_keyboard(),
        )
        return

    try:
        if photo and os.path.exists(photo):
            await message.answer_photo(
                FSInputFile(photo),
                caption=text,
                parse_mode="HTML",
                reply_markup=markup,
            )
        else:
            await message.answer(text, parse_mode="HTML", reply_markup=markup)
    except Exception as exc:
        logger.warning("Could not show broadcast preview: %s", exc)
        await message.answer(
            "⚠️ Не вдалося показати прев'ю. Перевірте текст і зображення.",
            reply_markup=cancel_keyboard(),
        )
        return

    total_count, _, _, _ = await users.get_users_for_stat()
    if total_count == 0:
        _remove_photo(photo)
        await state.clear()
        await message.answer(
            "⚠️ У базі поки немає одержувачів. Користувач має хоча б раз "
            "відкрити бота й натиснути /start, після цього запустіть розсилку знову."
        )
        return
    await message.answer(
        f"📬 Відправити розсилку приблизно {total_count} користувачам?",
        reply_markup=keyboard(("Так", "send_broadcast_yes"), ("Ні", "cancel")),
    )
    await state.set_state(None)


@router.callback_query(F.data == "newspaper")
async def start_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _ensure_admin_callback(callback):
        return

    old_data = await state.get_data()
    _remove_photo(old_data.get("photo"))
    await state.clear()
    await state.set_state(BroadcastState.text)
    if callback.message is not None:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            "✏️ Введіть текст розсилки:",
            reply_markup=cancel_keyboard(),
        )
    await callback.answer()


@router.message(BroadcastState.text)
async def receive_text(message: Message, state: FSMContext) -> None:
    if not await _ensure_admin_message(message):
        await state.clear()
        return
    if not message.text:
        await message.answer(
            "Надішліть текстове повідомлення.",
            reply_markup=cancel_keyboard(),
        )
        return

    if len(message.text) > 4096:
        await message.answer(
            "⚠️ Текст перевищує ліміт Telegram у 4096 символів. Надішліть коротший текст.",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(
        text=message.html_text,
        plain_text_length=len(message.text),
    )
    await state.set_state(BroadcastState.photo)
    await message.answer(
        "📸 Надішліть фото або введіть `-` для пропуску.",
        reply_markup=cancel_keyboard(),
    )


@router.message(BroadcastState.photo)
async def receive_photo(message: Message, state: FSMContext) -> None:
    if not await _ensure_admin_message(message):
        await state.clear()
        return

    if (message.text or "").strip() == "-":
        await state.update_data(photo=None)
    elif message.photo and message.bot is not None:
        data = await state.get_data()
        if data.get("plain_text_length", 0) > 1024:
            await message.answer(
                "⚠️ Текст перевищує ліміт підпису до фото (1024 символи). "
                "Скасуйте розсилку та скоротіть текст або надішліть його без фото.",
                reply_markup=cancel_keyboard(),
            )
            return
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        path = str(IMG_DIR / f"newspaper_{uuid4().hex}.jpg")
        try:
            await message.bot.download(message.photo[-1], destination=path)
        except Exception as exc:
            logger.warning("Could not download broadcast photo: %s", exc)
            await message.answer(
                "⚠️ Не вдалося завантажити фото. Спробуйте ще раз.",
                reply_markup=cancel_keyboard(),
            )
            return
        await state.update_data(photo=path)
    else:
        await message.answer(
            "Надішліть фото або `-`.",
            reply_markup=cancel_keyboard(),
        )
        return

    await message.answer(
        "🔘 Додати кнопку до повідомлення?",
        reply_markup=keyboard(("Так", "add_button_yes"), ("Ні", "add_button_no")),
    )
    await state.set_state(None)


@router.callback_query(F.data == "add_button_yes")
async def add_button_yes(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _ensure_admin_callback(callback):
        return
    await state.set_state(BroadcastState.button_text)
    if callback.message is not None:
        await callback.message.answer(
            "📝 Введіть текст кнопки:",
            reply_markup=cancel_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data == "add_button_no")
async def add_button_no(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _ensure_admin_callback(callback):
        return
    await state.update_data(button=False)
    if callback.message is not None:
        await show_preview(callback.message, state)
    await callback.answer()


@router.message(BroadcastState.button_text)
async def receive_button_text(message: Message, state: FSMContext) -> None:
    if not await _ensure_admin_message(message):
        await state.clear()
        return
    text = (message.text or "").strip()
    if not text or len(text) > 64:
        await message.answer(
            "Надішліть текст кнопки (до 64 символів).",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(button_text=text)
    await state.set_state(BroadcastState.button_url)
    await message.answer("🔗 Введіть посилання:", reply_markup=cancel_keyboard())


@router.message(BroadcastState.button_url)
async def receive_button_url(message: Message, state: FSMContext) -> None:
    if not await _ensure_admin_message(message):
        await state.clear()
        return
    url = (message.text or "").strip()
    if not _valid_button_url(url):
        await message.answer(
            "⚠️ Посилання має починатися з http:// або https://. Спробуйте ще раз:",
            reply_markup=cancel_keyboard(),
        )
        return

    await state.update_data(button=True, button_url=url)
    await show_preview(message, state)


@router.callback_query(F.data == "send_broadcast_yes")
async def send_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _ensure_admin_callback(callback):
        return

    data = await state.get_data()
    text = data.get("text")
    photo = data.get("photo")
    if not text or callback.bot is None:
        _remove_photo(photo)
        await state.clear()
        await callback.answer("⚠️ Дані розсилки втрачено.", show_alert=True)
        return

    markup = None
    if data.get("button") and data.get("button_text") and data.get("button_url"):
        markup = url_keyboard(data["button_text"], data["button_url"])

    if photo and not os.path.exists(photo):
        logger.warning("Broadcast photo is missing: %s", photo)
        photo = None

    plain_text_length = data.get("plain_text_length", len(text))
    if (photo and plain_text_length > 1024) or (
        not photo and plain_text_length > 4096
    ):
        _remove_photo(photo)
        await state.clear()
        await callback.answer(
            "⚠️ Текст розсилки перевищує ліміт Telegram.", show_alert=True
        )
        return

    await callback.answer("📬 Розсилку запущено…")
    await state.clear()

    success = failed = 0
    try:
        _, all_users, _, _ = await users.get_users_for_stat()
        if not all_users:
            _remove_photo(photo)
            if callback.message is not None:
                await callback.message.answer(
                    "⚠️ Розсилку не відправлено: у базі немає одержувачів. "
                    "Нехай користувачі спершу натиснуть /start."
                )
            return
        logger.info(
            "Starting broadcast to %s users (photo=%s).",
            len(all_users),
            bool(photo),
        )
        for user_id, *_ in all_users:
            try:
                for attempt in range(3):
                    try:
                        if photo:
                            await callback.bot.send_photo(
                                user_id,
                                FSInputFile(photo),
                                caption=text,
                                parse_mode="HTML",
                                reply_markup=markup,
                            )
                        else:
                            await callback.bot.send_message(
                                user_id,
                                text,
                                parse_mode="HTML",
                                reply_markup=markup,
                            )
                        success += 1
                        break
                    except TelegramRetryAfter as exc:
                        if attempt == 2:
                            raise
                        await asyncio.sleep(exc.retry_after + 0.5)
            except Exception as exc:
                failed += 1
                logger.warning(
                    "Broadcast to user %s failed (%s): %s",
                    user_id,
                    type(exc).__name__,
                    exc,
                )
            await asyncio.sleep(BROADCAST_DELAY)
    except Exception:
        logger.exception("Could not complete broadcast.")
        failed += 1
    finally:
        _remove_photo(photo)

    logger.info(
        "Broadcast finished: delivered=%s failed=%s.", success, failed
    )
    if callback.message is not None:
        await callback.message.answer(
            f"Розсилку завершено.\n\n"
            f"👥 Одержувачів: {success + failed}\n"
            f"📨 Доставлено: {success}\n"
            f"⚠️ Не доставлено: {failed}"
        )


@router.callback_query(F.data == "cancel")
async def cancel_action(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _ensure_admin_callback(callback):
        return

    data = await state.get_data()
    _remove_photo(data.get("photo"))
    await state.clear()
    if callback.message is not None:
        try:
            await callback.message.delete()
        except Exception:
            pass
    await callback.answer("Дію скасовано")
