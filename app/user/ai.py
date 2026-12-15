import logging
from pathlib import Path

from aiogram import F, Router
from aiogram.enums import ChatAction
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto, Message

from app.keyboards import get_ai_menu
from app.services.ai import AIClient, AIClientError
from app.utils import safe_edit_message, split_text

from .start import check_is_admin, send_start_screen

logger = logging.getLogger(__name__)

router = Router()
ai_client = AIClient()
AI_PHOTO = Path(__file__).resolve().parents[1] / "img" / "ai.png"
AI_PHOTO_FILE_ID = ""

MAX_PROMPT_LENGTH = 4000
HISTORY_LIMIT = 12  # Six user/assistant exchanges.

AI_INTRO_TEXT = (
    "<b>🤖 NEXORA AI</b>\n"
    "Твій помічник з криптовалютного ринку.\n\n"
    "Запитай про:\n"
    "• монети, тренди та базові метрики;\n"
    "• ризики й управління капіталом;\n"
    "• терміни, стратегії та ринкові сценарії.\n\n"
    "<i>Напиши своє запитання текстом. Відповіді NEXORA AI не є "
    "фінансовою порадою.</i>\n\n"
    "<i>Щоб вийти з режиму AI, надішли /cancel або натисни кнопку нижче.</i>"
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
            "Напиши нове запитання текстом.",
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
        "✍️ Напиши запитання текстом — так NEXORA AI зможе відповісти."
    )
