"""Resilient HTTP clients built on ``httpx``.

What you get over a bare ``httpx.Client``:

* sane timeouts and a browser-like ``User-Agent`` by default,
* automatic retries with backoff for network errors, 429 and 5xx responses,
* ``Retry-After`` header support,
* optional client-side rate limiting (:class:`botkit.retry.RateLimiter`),
* optional proxy (common need for bots running in Iran).

Example::

    from botkit.http import HttpClient

    with HttpClient(base_url="https://api.example.com", rate_limit=(5, 1)) as http:
        data = http.get_json("/items", params={"page": 1})
"""

from __future__ import annotations

import asyncio
import logging
import time
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from .retry import RateLimiter, backoff_delays

__all__ = ["DEFAULT_USER_AGENT", "RETRY_STATUSES", "AsyncHttpClient", "HttpClient"]

log = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
RETRY_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504})
_RETRY_EXC = (httpx.TransportError,)


def _retry_after(response: httpx.Response, cap: float) -> float | None:
    value = response.headers.get("Retry-After")
    if not value:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = parsedate_to_datetime(value).timestamp() - time.time()
        except (TypeError, ValueError):
            return None
    return max(0.0, min(seconds, cap))


class _Base:
    def __init__(
        self,
        *,
        base_url: str = "",
        timeout: float = 20.0,
        retries: int = 3,
        backoff: float = 0.5,
        max_backoff: float = 30.0,
        retry_statuses: frozenset[int] = RETRY_STATUSES,
        rate_limit: tuple[float, float] | RateLimiter | None = None,
        headers: dict[str, str] | None = None,
        proxy: str | None = None,
        raise_for_status: bool = True,
        **httpx_kwargs: Any,
    ) -> None:
        self.retries = max(1, retries)
        self.backoff = backoff
        self.max_backoff = max_backoff
        self.retry_statuses = retry_statuses
        self.raise_for_status = raise_for_status
        if isinstance(rate_limit, tuple):
            rate_limit = RateLimiter(*rate_limit)
        self.limiter = rate_limit
        self._client_kwargs: dict[str, Any] = {
            "base_url": base_url,
            "timeout": httpx.Timeout(timeout),
            "headers": {"User-Agent": DEFAULT_USER_AGENT, **(headers or {})},
            "follow_redirects": True,
            **httpx_kwargs,
        }
        if proxy:
            self._client_kwargs["proxy"] = proxy

    def _delays(self) -> list[float]:
        return backoff_delays(self.retries, self.backoff, 2.0, self.max_backoff)

    def _should_retry(self, response: httpx.Response) -> bool:
        return response.status_code in self.retry_statuses

    def _finish(self, response: httpx.Response) -> httpx.Response:
        if self.raise_for_status:
            response.raise_for_status()
        return response


class HttpClient(_Base):
    """Synchronous client. Use as a context manager or call :meth:`close`."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.client = httpx.Client(**self._client_kwargs)

    def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        delays = self._delays()
        for attempt in range(1, self.retries + 1):
            if self.limiter:
                self.limiter.acquire()
            try:
                response = self.client.request(method, url, **kwargs)
            except _RETRY_EXC as exc:
                if attempt == self.retries:
                    raise
                delay = delays[attempt - 1]
                log.warning("%s %s failed: %r, retry in %.1fs", method, url, exc, delay)
                time.sleep(delay)
                continue
            if self._should_retry(response) and attempt < self.retries:
                delay = _retry_after(response, self.max_backoff) or delays[attempt - 1]
                log.warning("%s %s -> %s, retry in %.1fs", method, url, response.status_code, delay)
                response.close()
                time.sleep(delay)
                continue
            return self._finish(response)
        raise AssertionError("unreachable")

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self.request("POST", url, **kwargs)

    def get_json(self, url: str, **kwargs: Any) -> Any:
        return self.get(url, **kwargs).json()

    def post_json(self, url: str, payload: Any, **kwargs: Any) -> Any:
        return self.post(url, json=payload, **kwargs).json()

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class AsyncHttpClient(_Base):
    """``asyncio`` client with the same behaviour as :class:`HttpClient`."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.client = httpx.AsyncClient(**self._client_kwargs)

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        delays = self._delays()
        for attempt in range(1, self.retries + 1):
            if self.limiter:
                await self.limiter.aacquire()
            try:
                response = await self.client.request(method, url, **kwargs)
            except _RETRY_EXC as exc:
                if attempt == self.retries:
                    raise
                delay = delays[attempt - 1]
                log.warning("%s %s failed: %r, retry in %.1fs", method, url, exc, delay)
                await asyncio.sleep(delay)
                continue
            if self._should_retry(response) and attempt < self.retries:
                delay = _retry_after(response, self.max_backoff) or delays[attempt - 1]
                log.warning("%s %s -> %s, retry in %.1fs", method, url, response.status_code, delay)
                await response.aclose()
                await asyncio.sleep(delay)
                continue
            return self._finish(response)
        raise AssertionError("unreachable")

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return await self.request("POST", url, **kwargs)

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        return (await self.get(url, **kwargs)).json()

    async def post_json(self, url: str, payload: Any, **kwargs: Any) -> Any:
        return (await self.post(url, json=payload, **kwargs)).json()

    async def aclose(self) -> None:
        await self.client.aclose()

    async def __aenter__(self) -> AsyncHttpClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()
