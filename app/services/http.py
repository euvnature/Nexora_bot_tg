from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

import aiohttp

from config import (
    HTTP_MAX_ATTEMPTS,
    HTTP_MAX_BACKOFF,
    HTTP_TIMEOUT,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504})


def host_for_url(url: str) -> str:
    try:
        return urlsplit(url).hostname or "unknown host"
    except ValueError:
        return "unknown host"


def proxy_for_url(url: str) -> str | None:
    """Return the system proxy for a URL, honoring no_proxy exclusions."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    if proxy_bypass(parsed.hostname):
        return None
    return getproxies().get(parsed.scheme.lower())


class HTTPTransportError(RuntimeError):
    """Safe transport error that does not expose URLs, proxy credentials or keys."""

    def __init__(self, host: str, reason: str) -> None:
        self.host = host
        self.reason = reason
        super().__init__(f"HTTP request to {host} failed ({reason}).")


class HTTPResponseTooLarge(RuntimeError):
    pass


@dataclass(frozen=True)
class HTTPResponse:
    status: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        content_type = next(
            (
                value
                for key, value in self.headers.items()
                if key.lower() == "content-type"
            ),
            "",
        )
        charset = "utf-8"
        for part in content_type.split(";")[1:]:
            key, separator, value = part.strip().partition("=")
            if separator and key.lower() == "charset":
                charset = value.strip(" \"'") or "utf-8"
                break
        try:
            return self.body.decode(charset, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")


class HTTPClient:
    """One lifecycle-managed aiohttp session for application HTTP requests."""

    def __init__(
        self,
        *,
        attempts: int = HTTP_MAX_ATTEMPTS,
        timeout: float = HTTP_TIMEOUT,
        max_backoff: float = HTTP_MAX_BACKOFF,
    ) -> None:
        self.attempts = max(1, attempts)
        self.timeout = max(1.0, timeout)
        self.max_backoff = max(0.1, max_backoff)
        self._session: aiohttp.ClientSession | None = None

    async def start(self) -> None:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.timeout, connect=10),
                connector=aiohttp.TCPConnector(limit=40, limit_per_host=10),
                trust_env=False,
            )
            logger.info("Shared HTTP client started (environment proxies enabled).")

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
        self._session = None
        logger.info("Shared HTTP client closed.")

    async def request_bytes(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: Any = None,
        data: Any = None,
        timeout: float | None = None,
        max_bytes: int = 2_000_000,
        attempts: int | None = None,
        retry_transport: bool | None = None,
    ) -> HTTPResponse:
        """Read a bounded response and retry only transient transport/status errors."""
        host = host_for_url(url)
        try:
            parsed = urlsplit(url)
        except ValueError:
            raise HTTPTransportError(host, "invalid URL") from None
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise HTTPTransportError(host, "invalid URL")
        retry_count = max(1, attempts if attempts is not None else self.attempts)
        should_retry_transport = (
            method.upper() in {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
            if retry_transport is None
            else retry_transport
        )
        if self._session is None or self._session.closed:
            await self.start()
        assert self._session is not None

        for attempt in range(1, retry_count + 1):
            try:
                request_timeout = aiohttp.ClientTimeout(
                    total=timeout or self.timeout,
                    connect=min(10.0, timeout or self.timeout),
                )
                async with self._session.request(
                    method,
                    url,
                    headers=headers,
                    json=json,
                    data=data,
                    timeout=request_timeout,
                    proxy=proxy_for_url(url),
                    allow_redirects=True,
                ) as response:
                    if (
                        response.status in RETRYABLE_STATUSES
                        and attempt < retry_count
                    ):
                        delay = self._retry_delay(response.headers, attempt)
                        logger.warning(
                            "HTTP %s from %s; retry %d/%d in %.1fs.",
                            response.status,
                            host,
                            attempt,
                            retry_count - 1,
                            delay,
                        )
                        response.release()
                        await asyncio.sleep(delay)
                        continue

                    content_length = response.headers.get("Content-Length")
                    if content_length:
                        try:
                            if int(content_length) > max_bytes:
                                raise HTTPResponseTooLarge(
                                    f"Response from {host} exceeds the size limit."
                                )
                        except ValueError:
                            pass
                    body = await response.content.read(max_bytes + 1)
                    if len(body) > max_bytes:
                        raise HTTPResponseTooLarge(
                            f"Response from {host} exceeds the size limit."
                        )
                    return HTTPResponse(
                        status=response.status,
                        headers=dict(response.headers),
                        body=body,
                    )
            except HTTPResponseTooLarge:
                raise
            except (aiohttp.ClientProxyConnectionError, aiohttp.ClientHttpProxyError) as exc:
                if attempt >= retry_count or not should_retry_transport:
                    logger.warning(
                        "Proxy connection to %s failed after %d attempt(s) (%s).",
                        host,
                        attempt,
                        type(exc).__name__,
                    )
                    raise HTTPTransportError(host, "proxy connection failure") from None
                delay = self._retry_delay({}, attempt)
                logger.warning(
                    "Proxy connection to %s failed; retry %d/%d in %.1fs.",
                    host,
                    attempt,
                    retry_count - 1,
                    delay,
                )
                await asyncio.sleep(delay)
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
                reason = "timeout" if isinstance(exc, asyncio.TimeoutError) else type(exc).__name__
                if attempt >= retry_count or not should_retry_transport:
                    logger.warning(
                        "HTTP request to %s failed after %d attempt(s): %s.",
                        host,
                        attempt,
                        reason,
                    )
                    raise HTTPTransportError(host, reason) from None
                delay = self._retry_delay({}, attempt)
                logger.warning(
                    "HTTP request to %s failed (%s); retry %d/%d in %.1fs.",
                    host,
                    reason,
                    attempt,
                    retry_count - 1,
                    delay,
                )
                await asyncio.sleep(delay)

        raise HTTPTransportError(host, "retry attempts exhausted")

    def _retry_delay(self, headers: Any, attempt: int) -> float:
        retry_after = headers.get("Retry-After") if headers else None
        if retry_after:
            try:
                return min(self.max_backoff, max(0.0, float(retry_after)))
            except ValueError:
                try:
                    retry_at = parsedate_to_datetime(retry_after)
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=timezone.utc)
                    remaining = (retry_at - datetime.now(timezone.utc)).total_seconds()
                    return min(self.max_backoff, max(0.0, remaining))
                except (TypeError, ValueError, OverflowError):
                    pass
        exponential = min(self.max_backoff, 0.5 * (2 ** (attempt - 1)))
        return min(self.max_backoff, exponential * random.uniform(0.8, 1.2))


http_client = HTTPClient()
