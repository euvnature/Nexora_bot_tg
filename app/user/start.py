import inspect
import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto, Message

from app.database import AdminsControl, UsersControl
from app.keyboards import get_admin_menu, get_start_menu
from app.paths import START_PHOTO
from app.settings.settings import Settings
from app.utils import safe_edit_message

logger = logging.getLogger(__name__)

router = Router()
admins = AdminsControl()
users = UsersControl()

START_TEXT = (
    '<b>Привіт<tg-emoji emoji-id="5802922303511596289">✋</tg-emoji></b>\n'
    'Я в крипті понад <b>3 роки</b> і розвиваю <b>NEXORA</b> як зручний простір для роботи з ринком.\n'
    '<i>Огляди, авторські сигнали та корисні розділи — усе під рукою</i><tg-emoji emoji-id="6033043185192670353">🗡</tg-emoji>\n\n'
    'Кнопки для навігації — нижче<tg-emoji emoji-id="5861898719951064835">☕️</tg-emoji>'
)

PHOTO_FILE_ID = ""
PHOTO_FILE_ID_KEY = "start_photo_file_id"
_cached_photo_file_id = ""


async def check_is_admin(user_id: int | None) -> bool:
    if user_id is None:
        return False
    result = admins.is_admin(user_id)
    if inspect.isawaitable(result):
        return bool(await result)
    return bool(result)


def get_start_text() -> str:
    return Settings().get("start_text") or START_TEXT


def _get_photo_file_id() -> str:
    global _cached_photo_file_id

    if PHOTO_FILE_ID:
        return PHOTO_FILE_ID
    if _cached_photo_file_id:
        return _cached_photo_file_id

    cached = Settings().get(PHOTO_FILE_ID_KEY)
    if isinstance(cached, str):
        _cached_photo_file_id = cached.strip()
    return _cached_photo_file_id


def _remember_photo_file_id(file_id: str) -> None:
    global _cached_photo_file_id

    file_id = (file_id or "").strip()
    if not file_id or file_id == _cached_photo_file_id:
        return

    _cached_photo_file_id = file_id
    if PHOTO_FILE_ID:
        return

    try:
        Settings().set(PHOTO_FILE_ID_KEY, file_id)
        logger.info("Start photo file_id cached in settings.json: %s", file_id)
    except OSError as exc:
        logger.warning("Could not cache start photo file_id: %s", exc)


async def send_start_screen(message: Message, is_admin: bool) -> None:
    text = get_start_text()
    markup = get_start_menu(is_admin=is_admin)

    photos: list[str | FSInputFile] = []
    cached_file_id = _get_photo_file_id()
    if cached_file_id:
        photos.append(cached_file_id)
    if START_PHOTO.exists():
        photos.append(FSInputFile(START_PHOTO))
    else:
        logger.error("Start photo not found: %s", START_PHOTO)

    for photo in photos:
        try:
            sent = await message.answer_photo(
                photo=photo,
                caption=text,
                parse_mode="HTML",
                reply_markup=markup,
            )
            if sent.photo:
                _remember_photo_file_id(sent.photo[-1].file_id)
            return
        except Exception as exc:
            logger.warning(
                "Could not send start photo (%s): %s",
                type(photo).__name__,
                exc,
            )

    await message.answer(text, parse_mode="HTML", reply_markup=markup)


async def restore_start_screen(message: Message, is_admin: bool) -> Message | None:
    """Restore the start banner when leaving a photo-based section."""
    text = get_start_text()
    markup = get_start_menu(is_admin=is_admin)
    photos: list[str | FSInputFile] = []
    cached_file_id = _get_photo_file_id()
    if cached_file_id:
        photos.append(cached_file_id)
    if START_PHOTO.is_file():
        photos.append(FSInputFile(START_PHOTO))

    for photo in photos:
        try:
            if message.photo:
                sent = await message.edit_media(
                    media=InputMediaPhoto(
                        media=photo,
                        caption=text,
                        parse_mode="HTML",
                    ),
                    reply_markup=markup,
                )
            else:
                sent = await message.answer_photo(
                    photo=photo,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=markup,
                )
                try:
                    await message.delete()
                except Exception:
                    pass

            if isinstance(sent, Message) and sent.photo:
                _remember_photo_file_id(sent.photo[-1].file_id)
            return sent if isinstance(sent, Message) else None
        except Exception as exc:
            logger.warning(
                "Could not restore start photo (%s): %s",
                type(photo).__name__,
                exc,
            )

    if message.photo:
        try:
            await message.delete()
        except Exception:
            pass
        return await message.answer(text, parse_mode="HTML", reply_markup=markup)
    return await safe_edit_message(message, text, markup, parse_mode="HTML")


@router.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    if message.from_user is not None:
        user = message.from_user
        try:
            await users.add_user(
                user_id=user.id,
                username=user.username,
                f_name=user.first_name,
                l_name=user.last_name,
                lang_code=user.language_code,
            )
        except Exception:
            logger.exception("Could not register Telegram user %s", user.id)
    is_admin = await check_is_admin(
        message.from_user.id if message.from_user else None
    )
    await send_start_screen(message, is_admin=is_admin)


@router.message(Command("admin"))
async def open_admin_command(message: Message, state: FSMContext) -> None:
    await state.clear()
    user_id = message.from_user.id if message.from_user else None
    if not await check_is_admin(user_id):
        await message.answer("⛔️ Немає доступу до адмін-панелі.")
        return

    await message.answer(
        "<b>Адмін-панель NEXORA</b>\nОбери дію:",
        parse_mode="HTML",
        reply_markup=get_admin_menu(),
    )


@router.callback_query(F.data == "open_admin_panel")
async def open_admin_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    user_id = callback.from_user.id if callback.from_user else None
    if not await check_is_admin(user_id):
        await callback.answer("Немає доступу", show_alert=True)
        return

    if callback.message is not None:
        await safe_edit_message(
            callback.message,
            "<b>Адмін-панель NEXORA</b>\nОбери дію:",
            get_admin_menu(),
        )
    await callback.answer()
