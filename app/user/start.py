import inspect
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from app.database import AdminsControl
from app.keyboards import get_admin_menu
from app.settings.settings import Settings

router = Router()
admins = AdminsControl()

START_TEXT = (
    '<b>Привіт<tg-emoji emoji-id="5802922303511596289">✋</tg-emoji></b>\n'
    'Я в крипті понад <b>3 роки</b> і розвиваю <b>NEXORA</b> як зручний простір для роботи з ринком.\n'
    '<i>Огляди, авторські сигнали та корисні розділи — усе під рукою</i><tg-emoji emoji-id="6033043185192670353">🗡</tg-emoji>\n\n'
    'Кнопки для навігації — нижче<tg-emoji emoji-id="5861898719951064835">☕️</tg-emoji>'
)

# app/user/start.py -> parents[1] це папка app/
APP_DIR = Path(__file__).resolve().parents[1]
PHOTO_PATH = APP_DIR / "img" / "start.png"
PHOTO_FILE_ID = ""


async def check_is_admin(user_id: int | None) -> bool:
    if user_id is None:
        return False
    result = admins.is_admin(user_id)
    if inspect.isawaitable(result):
        return bool(await result)
    return bool(result)


def get_start_menu(is_admin: bool = False) -> InlineKeyboardMarkup | None:
    builder = InlineKeyboardBuilder()
    builder.button(text="🤖 NEXORA AI", callback_data="nav_nexora_ai")
    builder.button(text="📰 Economic News", callback_data="nav_economic_news")
    builder.adjust(1)

    if is_admin:
        builder.row()
        builder.button(text="🛡 Адмін-панель", callback_data="open_admin_panel")

    return builder.as_markup()


@router.message(CommandStart())
async def start(message: Message) -> None:
    settings = Settings()
    text = settings.get("start_text") or START_TEXT
    is_admin = await check_is_admin(message.from_user.id if message.from_user else None)
    markup = get_start_menu(is_admin=is_admin)

    if PHOTO_FILE_ID:
        photo = PHOTO_FILE_ID
    elif PHOTO_PATH.exists():
        photo = FSInputFile(PHOTO_PATH)
    else:
        print(f"[ERROR] Файл не знайдено: {PHOTO_PATH}")
        await message.answer(text, parse_mode="HTML", reply_markup=markup)
        return

    try:
        sent = await message.answer_photo(
            photo=photo,
            caption=text,
            parse_mode="HTML",
            reply_markup=markup,
        )
        if not PHOTO_FILE_ID and sent.photo:
            print(f"[START PHOTO FILE_ID]: {sent.photo[-1].file_id}")
    except Exception as e:
        print(f"[ERROR] Не вдалося відправити фото: {e}")
        await message.answer(text, parse_mode="HTML", reply_markup=markup)


@router.callback_query(F.data == "nav_nexora_ai")
async def nav_nexora_ai(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "<b>🤖 NEXORA AI</b>\nРозділ у розробці.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "nav_economic_news")
async def nav_economic_news(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "<b>📰 Economic News</b>\nРозділ у розробці.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("admin"))
async def open_admin_command(message: Message) -> None:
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
async def open_admin_callback(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id if callback.from_user else None
    if not await check_is_admin(user_id):
        await callback.answer("Немає доступу", show_alert=True)
        return

    await callback.message.answer(
        "<b>Адмін-панель NEXORA</b>\nОбери дію:",
        parse_mode="HTML",
        reply_markup=get_admin_menu(),
    )
    await callback.answer()