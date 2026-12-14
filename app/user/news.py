import html
import logging
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from app.keyboards import get_news_menu
from app.services.news import NewsItem, fetch_economic_news
from app.utils import safe_edit_message

logger = logging.getLogger(__name__)

router = Router()

LOADING_TEXT = "<b>📰 Economic News</b>\n⏳ Завантажую актуальні новини…"


def _format_item(index: int, item: NewsItem) -> str:
    title = html.escape(item.title, quote=False)
    url = html.escape(item.url, quote=True)
    source = html.escape(item.source, quote=False)

    date = ""
    if item.published:
        date = item.published.strftime("%d.%m.%Y %H:%M UTC")

    meta = " • ".join(part for part in (source, date) if part)
    text = f'{index}. <a href="{url}">{title}</a>'
    if meta:
        text += f"\n<i>{meta}</i>"
    return text


def build_news_text(items: list[NewsItem]) -> str:
    header = (
        "<b>📰 Economic News</b>\n"
        "<i>Останні макроекономічні новини та події ринків</i>"
    )
    if not items:
        return (
            f"{header}\n\n"
            "😔 Не вдалося отримати новини.\n"
            "Спробуй оновити трохи пізніше."
        )

    updated = (
        f"<i>Оновлено: {datetime.now(timezone.utc):%d.%m.%Y %H:%M} UTC</i>"
    )
    visible = list(items)
    while visible:
        blocks = [header, ""]
        blocks.extend(
            _format_item(index, item)
            for index, item in enumerate(visible, 1)
        )
        blocks.extend(["", updated])
        text = "\n".join(blocks)
        if len(text) <= 4000:
            return text
        visible.pop()

    return f"{header}\n\n😔 Не вдалося підготувати новини до показу."


async def _show_news(
    callback: CallbackQuery,
    state: FSMContext,
    loading_answer: str,
    force_refresh: bool = False,
) -> None:
    await state.clear()
    if callback.message is None:
        await callback.answer()
        return

    await callback.answer(loading_answer)

    target = await safe_edit_message(
        callback.message,
        LOADING_TEXT,
        get_news_menu(),
    )
    if target is None:
        target = callback.message

    try:
        items = await fetch_economic_news(force_refresh=force_refresh)
    except Exception:
        logger.exception("Could not load economic news.")
        items = []

    await safe_edit_message(target, build_news_text(items), get_news_menu())


@router.callback_query(F.data == "nav_economic_news")
async def open_economic_news(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await _show_news(callback, state, "⏳ Завантажую новини…")


@router.callback_query(F.data == "news_refresh")
async def refresh_economic_news(
    callback: CallbackQuery,
    state: FSMContext,
) -> None:
    await _show_news(
        callback,
        state,
        "🔄 Оновлюю новини…",
        force_refresh=True,
    )
