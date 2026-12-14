from aiogram.types import InlineKeyboardMarkup, Message
from aiogram.exceptions import TelegramBadRequest


def split_text(text: str, limit: int = 3900) -> list[str]:
    """Split a long text into Telegram-friendly chunks."""
    text = (text or "").strip()
    if not text:
        return []

    parts: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        parts.append(text[:cut].strip())
        text = text[cut:].strip()

    if text:
        parts.append(text)
    return [part for part in parts if part]


async def safe_edit_message(
    message: Message,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    parse_mode: str | None = "HTML",
) -> Message | None:
    """Edit a message when possible, or send a replacement when it has no text."""
    has_media = any(
        (
            message.photo,
            message.video,
            message.document,
            message.animation,
            message.audio,
            message.voice,
        )
    )

    # Telegram rejects editMessageText for media messages and rejects
    # editMessageCaption when the media has no caption. Avoid both cases.
    if has_media and message.caption is None:
        return await message.answer(
            text=text,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
        )
    if not has_media and message.text is None:
        return await message.answer(
            text=text,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
        )

    try:
        if has_media:
            return await message.edit_caption(
                caption=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            )
        return await message.edit_text(
            text=text,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return message

        # The message may be too old or may not support editing. Sending a new
        # one keeps the navigation usable instead of breaking the callback.
        try:
            return await message.answer(
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            )
        except TelegramBadRequest:
            return None
