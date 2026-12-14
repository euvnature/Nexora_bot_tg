from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree

import aiohttp

from config import (
    CRYPTO_NEWS_RSS_URLS,
    ECON_NEWS_CACHE_TTL,
    ECON_NEWS_LIMIT,
    ECON_NEWS_RSS_URLS,
)

logger = logging.getLogger(__name__)

_ATOM_NS = "{http://www.w3.org/2005/Atom}"
_DC_DATE = "{http://purl.org/dc/elements/1.1/}date"
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; NEXORA/1.0; "
        "+https://t.me/NexoraVectorBot)"
    )
}
_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)
_MAX_FEED_BYTES = 2_000_000


@dataclass(frozen=True)
class NewsItem:
    title: str
    url: str
    source: str
    published: datetime | None
    summary: str = ""


_cache: dict[str, tuple[float, list[NewsItem]]] = {}


def _clean(value: str | None, limit: int = 0) -> str:
    text = _SPACE_RE.sub(" ", html.unescape(_HTML_TAG_RE.sub(" ", value or ""))).strip()
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def _parse_datetime(value: str | None) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None

    parsed: datetime | None = None
    try:
        parsed = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        parsed = None

    if parsed is None:
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
                try:
                    parsed = datetime.strptime(raw, fmt)
                    break
                except ValueError:
                    continue

    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _make_item(
    title: str | None,
    url: str | None,
    source: str,
    published: str | None,
    summary: str | None = None,
) -> NewsItem | None:
    clean_title = _clean(title, 160)
    clean_url = (url or "").strip()
    if not clean_title or not clean_url.startswith(("http://", "https://")):
        return None
    return NewsItem(
        title=clean_title,
        url=clean_url,
        source=_clean(source, 60) or "RSS",
        published=_parse_datetime(published),
        summary=_clean(summary, 320),
    )


def _parse_atom(root: ElementTree.Element) -> list[NewsItem]:
    source = _clean(root.findtext(f"{_ATOM_NS}title"), 60) or "Atom"
    items: list[NewsItem] = []

    for entry in root.findall(f"{_ATOM_NS}entry"):
        link = ""
        for link_element in entry.findall(f"{_ATOM_NS}link"):
            if link_element.get("rel") in (None, "", "alternate"):
                link = link_element.get("href") or ""
                if link:
                    break

        item = _make_item(
            entry.findtext(f"{_ATOM_NS}title"),
            link,
            source,
            entry.findtext(f"{_ATOM_NS}published")
            or entry.findtext(f"{_ATOM_NS}updated"),
            entry.findtext(f"{_ATOM_NS}summary")
            or entry.findtext(f"{_ATOM_NS}content"),
        )
        if item:
            items.append(item)

    return items


def parse_feed(payload: bytes) -> list[NewsItem]:
    """Parse RSS 2.0 or Atom XML into a list of news items."""
    root = ElementTree.fromstring(payload)
    if root.tag == f"{_ATOM_NS}feed":
        return _parse_atom(root)

    channel = root.find("channel")
    if channel is None:
        return []

    source = _clean(channel.findtext("title"), 60) or "RSS"
    items: list[NewsItem] = []
    for entry in channel.findall("item"):
        item = _make_item(
            entry.findtext("title"),
            entry.findtext("link"),
            source,
            entry.findtext("pubDate") or entry.findtext(_DC_DATE),
            entry.findtext("description")
            or entry.findtext("{http://purl.org/rss/1.0/modules/content/}encoded"),
        )
        if item:
            items.append(item)

    return items


async def _fetch_feed(
    session: aiohttp.ClientSession,
    url: str,
) -> list[NewsItem]:
    async with session.get(url, timeout=_REQUEST_TIMEOUT) as response:
        response.raise_for_status()
        payload = await response.content.read(_MAX_FEED_BYTES + 1)
    if len(payload) > _MAX_FEED_BYTES:
        raise ValueError(f"feed is too large ({len(payload)} bytes)")
    return parse_feed(payload)


async def fetch_news(
    category: str = "macro",
    limit: int | None = None,
    force_refresh: bool = False,
) -> list[NewsItem]:
    """Fetch and merge configured news feeds for a section category.

    Results are cached briefly so repeated button presses do not hammer the
    sources. Use ``force_refresh=True`` for the "refresh" action.
    """
    global _cache

    category = "crypto" if category == "crypto" else "macro"
    feed_urls = CRYPTO_NEWS_RSS_URLS if category == "crypto" else ECON_NEWS_RSS_URLS
    limit = max(1, min(limit or ECON_NEWS_LIMIT, 20))
    now = time.monotonic()

    if (
        not force_refresh
        and category in _cache
        and now - _cache[category][0] < ECON_NEWS_CACHE_TTL
    ):
        return _cache[category][1][:limit]

    if not feed_urls:
        return []

    async with aiohttp.ClientSession(headers=_HEADERS) as session:
        results = await asyncio.gather(
            *(_fetch_feed(session, url) for url in feed_urls),
            return_exceptions=True,
        )

    merged: list[NewsItem] = []
    for url, result in zip(feed_urls, results):
        if isinstance(result, Exception):
            logger.warning("Could not load news feed %s: %s", url, result)
            continue
        merged.extend(result)

    if not merged:
        if category in _cache:
            logger.warning("All news feeds failed; using cached items.")
            return _cache[category][1][:limit]
        return []

    fallback_date = datetime.min.replace(tzinfo=timezone.utc)
    merged.sort(key=lambda item: item.published or fallback_date, reverse=True)

    unique: list[NewsItem] = []
    seen: set[str] = set()
    for item in merged:
        key = item.title.casefold()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)

    _cache[category] = (now, unique)
    return unique[:limit]


async def fetch_economic_news(
    limit: int | None = None,
    force_refresh: bool = False,
) -> list[NewsItem]:
    """Backward-compatible helper for the macro news category."""
    return await fetch_news("macro", limit=limit, force_refresh=force_refresh)
