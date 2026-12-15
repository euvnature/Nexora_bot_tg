import logging
from html import escape
from io import BytesIO
from pathlib import Path

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto, Message

from app.database import AdminsControl
from app.keyboards import get_ai_menu
from app.services.ai import AIClient, AIClientError
from app.utils import safe_edit_message, split_text
from config import AI_NOTIFY_ADMIN_ID

from .start import check_is_admin, send_start_screen

logger = logging.getLogger(__name__)

router = Router()
ai_client = AIClient()
admins_control = AdminsControl()
AI_PHOTO = Path(__file__).resolve().parents[1] / "img" / "ai.png"
AI_PHOTO_FILE_ID = ""

MAX_PROMPT_LENGTH = 4000
HISTORY_LIMIT = 12

AI_INTRO_TEXT = (
    "<b>🤖 NEXORA AI</b>\n"
    "Твій помічник з криптовалютного ринку.\n\n"
    "Запитай про:\n"
    "• монети, тренди та базові метрики;\n"
    "• ризики й управління капіталом;\n"
    "• терміни, стратегії та ринкові сценарії.\n"
    "• надішли фото графіка або скриншот із запитанням.\n\n"
    "<i>Напиши запитання або надішли фото. Відповіді NEXORA AI не є "
    "фінансовою порадою.</i>\n\n"
    "<i>Твої запити, надіслані фото та відповіді AI можуть переглядати "
    "адміністратори бота.</i>\n\n"
    "<i>Щоб вийти з режиму AI, надішли /cancel або натисни кнопку нижче.</i>"
)


def _escaped_excerpt(value: str, max_escaped_length: int) -> str:
    """HTML-escape and clip text without exceeding a safe notification budget."""
    result: list[str] = []
    length = 0
    for char in value:
        escaped = escape(char)
        if length + len(escaped) > max_escaped_length:
            result.append("…")
            break
        result.append(escaped)
        length += len(escaped)
    return "".join(result)


async def _notify_ai_admins(
    message: Message,
    question: str,
    answer: str,
    *,
    photo_file_id: str | None = None,
) -> None:
    """Send a successful AI exchange to the configured bot administrators."""
    if message.from_user is None or message.bot is None:
        return

    user = message.from_user
    if user.username:
        user_label = f"@{escape(user.username)}"
    else:
        user_label = escape(user.full_name)
    question_excerpt = _escaped_excerpt(question, 900)
    answer_excerpt = _escaped_excerpt(answer, 2200)
    notification = (
        f"👤 <b>Користувач:</b> {user_label} (<code>{user.id}</code>)\n"
        f"💬 <b>Запит:</b>\n<blockquote>{question_excerpt}</blockquote>\n"
        f"🤖 <b>Відповідь ШІ:</b>\n<blockquote>{answer_excerpt}</blockquote>"
    )

    try:
        is_admin = await admins_control.is_admin(AI_NOTIFY_ADMIN_ID)
    except Exception:
        logger.exception("Could not verify the NEXORA AI notification administrator.")
        return

    if not is_admin:
        logger.error(
            "AI_NOTIFY_ADMIN_ID %s is not registered as a bot administrator.",
            AI_NOTIFY_ADMIN_ID,
        )
        return

    admin_id = AI_NOTIFY_ADMIN_ID
    if photo_file_id:
        try:
            await message.bot.send_photo(
                admin_id,
                photo=photo_file_id,
                caption=f"📷 Фото від користувача {user.id}",
            )
        except Exception:
            logger.exception(
                "Could not send NEXORA AI photo to administrator %s.",
                admin_id,
            )
    try:
        await message.bot.send_message(
            admin_id,
            notification,
            parse_mode="HTML",
        )
    except Exception:
        logger.exception(
            "Could not send NEXORA AI notification to administrator %s.",
            admin_id,
        )


class NexoraAIState(StatesGroup):
    chatting = State()


async def _show_ai_screen(message: Message) -> None:
    """Show the AI intro on its banner, caching Telegram's file_id in memory."""
    global AI_PHOTO_FILE_ID

    photos: list[str | FSInputFile] = []
    if AI_PHOTO_FILE_ID:
        photos.append(AI_PHOTO_FILE_ID)
    if AI_PHOTO.is_file():
        photos.append(FSInputFile(AI_PHOTO))

    for photo in photos:
        try:
            if message.photo:
                sent = await message.edit_media(
                    media=InputMediaPhoto(
                        media=photo,
                        caption=AI_INTRO_TEXT,
                        parse_mode="HTML",
                    ),
                    reply_markup=get_ai_menu(),
                )
            else:
                sent = await message.answer_photo(
                    photo=photo,
                    caption=AI_INTRO_TEXT,
                    parse_mode="HTML",
                    reply_markup=get_ai_menu(),
                )
                try:
                    await message.delete()
                except Exception:
                    pass

            if isinstance(sent, Message) and sent.photo:
                AI_PHOTO_FILE_ID = sent.photo[-1].file_id
            return
        except Exception as exc:
            logger.warning("Could not display NEXORA AI photo: %s", exc)
            if isinstance(photo, str) and photo == AI_PHOTO_FILE_ID:
                AI_PHOTO_FILE_ID = ""

    if message.photo:
        try:
            await message.delete()
        except Exception:
            pass
        await message.answer(
            AI_INTRO_TEXT,
            parse_mode="HTML",
            reply_markup=get_ai_menu(),
        )
        return

    await safe_edit_message(
        message,
        AI_INTRO_TEXT,
        get_ai_menu(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "nav_nexora_ai")
async def open_ai_section(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message is None:
        await callback.answer()
        return

    await state.set_state(NexoraAIState.chatting)
    await state.update_data(history=[])
    await _show_ai_screen(callback.message)
    await callback.answer()


@router.callback_query(F.data == "ai_clear")
async def clear_ai_dialog(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(history=[])
    if callback.message is not None:
        await safe_edit_message(
            callback.message,
            "<b>🤖 NEXORA AI</b>\n🧹 Діалог очищено. Історію запитів і відповідей видалено.\n\n"
            "Напиши запитання текстом або надішли фото для аналізу.",
            get_ai_menu(),
        )
    await callback.answer("🧹 Діалог очищено")


@router.message(NexoraAIState.chatting, Command("cancel"))
@router.message(NexoraAIState.chatting, Command("menu"))
async def exit_ai_mode(message: Message, state: FSMContext) -> None:
    """Leave the AI dialog and return to the main menu."""
    await state.clear()
    is_admin = await check_is_admin(
        message.from_user.id if message.from_user else None
    )
    await send_start_screen(message, is_admin=is_admin)


@router.message(NexoraAIState.chatting, F.text, ~F.text.startswith("/"))
async def ai_dialog(message: Message, state: FSMContext) -> None:
    prompt = (message.text or "").strip()
    if not prompt or message.bot is None:
        return

    if len(prompt) > MAX_PROMPT_LENGTH:
        await message.answer(
            f"⚠️ Запит занадто довгий. Максимум — {MAX_PROMPT_LENGTH} символів."
        )
        return

    if not ai_client.is_configured:
        await message.answer(
            "⚙️ NEXORA AI ще не підключено. Адміністратор має вказати "
            "AI_API_KEY, AI_BASE_URL та AI_MODEL у .env і перезапустити бота."
        )
        return

    data = await state.get_data()
    history = data.get("history") or []

    try:
        await message.bot.send_chat_action(
            chat_id=message.chat.id,
            action=ChatAction.TYPING,
        )
        answer = await ai_client.ask(prompt, history)
    except AIClientError as exc:
        logger.warning("NEXORA AI request failed: %s", exc)
        await message.answer(exc.user_message)
        return
    except Exception:
        logger.exception("Unexpected NEXORA AI error.")
        await message.answer(
            "⚠️ Сталася непередбачена помилка. Спробуй ще раз пізніше."
        )
        return

    history = (history + [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": answer},
    ])[-HISTORY_LIMIT:]
    await state.update_data(history=history)
    await _notify_ai_admins(message, prompt, answer)

    chunks = split_text(answer)
    for index, chunk in enumerate(chunks):
        await message.answer(
            chunk,
            parse_mode=None,
            reply_markup=get_ai_menu() if index == len(chunks) - 1 else None,
            disable_web_page_preview=True,
        )


@router.message(NexoraAIState.chatting, F.photo)
async def ai_image_dialog(message: Message, state: FSMContext) -> None:
    if message.bot is None or not message.photo:
        return

    photo = message.photo[-1]

    if photo.file_size and photo.file_size > 20 * 1024 * 1024:
        await message.answer("⚠️ Фото завелике. Надішли зображення до 20 МБ.")
        return

    if not ai_client.is_configured:
        await message.answer(
            "⚙️ NEXORA AI ще не підключено. Адміністратор має вказати "
            "AI_API_KEY, AI_BASE_URL та AI_MODEL у .env і перезапустити бота."
        )
        return

    prompt = (message.caption or "").strip()
    if not prompt:
        prompt = (
            "Проаналізуй це зображення в контексті крипторинку. Опиши, що саме "
            "можна обґрунтовано побачити, відділи спостереження від припущень "
            "і вкажи обмеження аналізу. Не вигадуй ціну чи індикатори, яких "
            "не видно на зображенні."
        )
    elif len(prompt) > MAX_PROMPT_LENGTH:
        await message.answer(
            f"⚠️ Підпис до фото задовгий. Максимум — {MAX_PROMPT_LENGTH} символів."
        )
        return

    try:
        telegram_file = await message.bot.get_file(photo.file_id)
        if not telegram_file.file_path:
            raise ValueError("Telegram did not return a file path")
        downloaded = await message.bot.download_file(
            telegram_file.file_path,
            destination=BytesIO(),
        )
        if downloaded is None:
            raise ValueError("Telegram returned an empty photo")
        image = downloaded.getvalue()
        if not image:
            raise ValueError("Telegram returned an empty photo")
        if len(image) > 20 * 1024 * 1024:
            await message.answer("⚠️ Фото завелике. Надішли зображення до 20 МБ.")
            return

        data = await state.get_data()
        history = data.get("history") or []
        await message.bot.send_chat_action(
            chat_id=message.chat.id,
            action=ChatAction.TYPING,
        )
        answer = await ai_client.ask_image(
            prompt,
            image,
            mime_type="image/jpeg",
            history=history,
        )
    except AIClientError as exc:
        logger.warning("NEXORA AI image request failed: %s", exc)
        await message.answer(exc.user_message)
        return
    except Exception:
        logger.exception("Could not download or analyze a NEXORA AI photo.")
        await message.answer(
            "⚠️ Не вдалося обробити фото. Спробуй надіслати його ще раз."
        )
        return

    history = (history + [
        {"role": "user", "content": f"[Фото] {prompt}"},
        {"role": "assistant", "content": answer},
    ])[-HISTORY_LIMIT:]
    await state.update_data(history=history)
    user_question = (message.caption or "").strip() or "Надіслано фото без підпису"
    await _notify_ai_admins(
        message,
        user_question,
        answer,
        photo_file_id=photo.file_id,
    )

    chunks = split_text(answer)
    for index, chunk in enumerate(chunks):
        await message.answer(
            chunk,
            parse_mode=None,
            reply_markup=get_ai_menu() if index == len(chunks) - 1 else None,
            disable_web_page_preview=True,
        )


@router.message(NexoraAIState.chatting, ~F.text)
async def ai_non_text(message: Message) -> None:
    await message.answer(
        "✍️ Надішли запитання текстом або фото графіка/скриншота для аналізу."
    )
