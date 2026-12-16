from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree import ElementTree

from app.services.http import (
    HTTPResponseTooLarge,
    HTTPTransportError,
    http_client,
    host_for_url,
)
from config import (
    ECON_NEWS_CACHE_TTL,
    ECON_NEWS_FALLBACK_RSS_URLS,
    ECON_NEWS_LIMIT,
    ECON_NEWS_RSS_URLS,
)

logger = logging.getLogger(__name__)

_ATOM_NS = "{http://www.w3.org/2005/Atom}"
_DC_DATE = "{http://purl.org/dc/elements/1.1/}date"
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")
_HEADERS = {
    "User-Agent": "NEXORA/1.0 (+https://t.me/NexoraVectorBot)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
}
_MAX_FEED_BYTES = 2_000_000


@dataclass(frozen=True)
class NewsItem:
    title: str
    url: str
    source: str
    published: datetime | None


@dataclass(frozen=True)
class _NewsCache:
    created_at: float
    items: tuple[NewsItem, ...]


class FeedHTTPError(RuntimeError):
    def __init__(self, host: str, status: int) -> None:
        self.host = host
        self.status = status
        super().__init__(f"RSS source {host} returned HTTP {status}.")


_cache: _NewsCache | None = None
_refresh_lock = asyncio.Lock()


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
        pass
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
) -> NewsItem | None:
    clean_title = _clean(title, 160)
    clean_url = (url or "").strip()
    try:
        parsed_url = urlsplit(clean_url)
    except ValueError:
        return None
    if (
        not clean_title
        or parsed_url.scheme not in {"http", "https"}
        or not parsed_url.hostname
    ):
        return None
    return NewsItem(
        title=clean_title,
        url=clean_url,
        source=_clean(source, 60) or "RSS",
        published=_parse_datetime(published),
    )


def _parse_atom(root: ElementTree.Element) -> list[NewsItem]:
    source = _clean(root.findtext(f"{_ATOM_NS}title"), 60) or "Atom"
    items: list[NewsItem] = []
    for entry in root.findall(f"{_ATOM_NS}entry"):
        link = ""
        for element in entry.findall(f"{_ATOM_NS}link"):
            if element.get("rel") in (None, "", "alternate"):
                link = element.get("href") or ""
                if link:
                    break
        item = _make_item(
            entry.findtext(f"{_ATOM_NS}title"),
            link,
            source,
            entry.findtext(f"{_ATOM_NS}published")
            or entry.findtext(f"{_ATOM_NS}updated"),
        )
        if item:
            items.append(item)
    return items


def parse_feed(payload: bytes) -> list[NewsItem]:
    """Parse RSS 2.0 or Atom XML without trusting external feed content."""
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
        )
        if item:
            items.append(item)
    return items


async def _fetch_feed(url: str) -> list[NewsItem]:
    host = host_for_url(url)
    response = await http_client.request_bytes(
        "GET",
        url,
        headers=_HEADERS,
        max_bytes=_MAX_FEED_BYTES,
    )
    if response.status < 200 or response.status >= 300:
        raise FeedHTTPError(host, response.status)
    return parse_feed(response.body)


def _deduplicate_and_sort(items: list[NewsItem]) -> list[NewsItem]:
    fallback_date = datetime.min.replace(tzinfo=timezone.utc)
    items.sort(key=lambda item: item.published or fallback_date, reverse=True)
    unique: list[NewsItem] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    for item in items:
        normalized_url = item.url.rstrip("/").casefold()
        normalized_title = item.title.casefold()
        if normalized_url in seen_urls or normalized_title in seen_titles:
            continue
        seen_urls.add(normalized_url)
        seen_titles.add(normalized_title)
        unique.append(item)
    return unique


async def fetch_economic_news(
    limit: int | None = None,
    force_refresh: bool = False,
) -> list[NewsItem]:
    """Fetch each configured source independently and return cached real items."""
    global _cache
    requested_limit = max(1, min(limit or ECON_NEWS_LIMIT, 20))
    now = time.monotonic()
    if (
        not force_refresh
        and _cache is not None
        and now - _cache.created_at < max(0, ECON_NEWS_CACHE_TTL)
    ):
        return list(_cache.items[:requested_limit])

    async with _refresh_lock:
        now = time.monotonic()
        if (
            not force_refresh
            and _cache is not None
            and now - _cache.created_at < max(0, ECON_NEWS_CACHE_TTL)
        ):
            return list(_cache.items[:requested_limit])
        feed_urls = tuple(dict.fromkeys(
            (*ECON_NEWS_RSS_URLS, *ECON_NEWS_FALLBACK_RSS_URLS)
        ))
        if not feed_urls:
            return []

        results = await asyncio.gather(
            *(_fetch_feed(url) for url in feed_urls),
            return_exceptions=True,
        )
        merged: list[NewsItem] = []
        for url, result in zip(feed_urls, results):
            host = host_for_url(url)
            if isinstance(result, FeedHTTPError):
                if result.status == 403:
                    logger.warning(
                        "RSS source %s denied access with HTTP 403; skipping it.", host
                    )
                elif result.status == 503:
                    logger.warning(
                        "RSS source %s is unavailable (HTTP 503); skipping it.", host
                    )
                else:
                    logger.warning(
                        "RSS source %s returned HTTP %s; skipping it.",
                        host,
                        result.status,
                    )
                continue
            if isinstance(result, (HTTPTransportError, HTTPResponseTooLarge)):
                logger.warning(
                    "Could not load RSS source %s (%s); skipping it.",
                    host,
                    type(result).__name__,
                )
                continue
            if isinstance(result, Exception):
                logger.warning(
                    "Could not parse RSS source %s (%s); skipping it.",
                    host,
                    type(result).__name__,
                )
                continue
            merged.extend(result)

        merged = _deduplicate_and_sort(merged)
        if not merged:
            if _cache is not None:
                logger.warning("All RSS sources failed; keeping the cached feed items.")
                return list(_cache.items[:requested_limit])
            return []

        _cache = _NewsCache(time.monotonic(), tuple(merged))
        return list(_cache.items[:requested_limit])
