"""Retries with exponential backoff, and rate limiting.

Both work for sync and ``async`` code.

Example::

    from botkit.retry import retry, RateLimiter

    @retry(attempts=5, on=(TimeoutError, ConnectionError))
    def fetch(): ...

    limiter = RateLimiter(rate=20, per=60)   # 20 calls per minute

    async def send(msg):
        async with limiter:
            await api.send(msg)
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import random
import threading
import time
from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Any, ParamSpec, TypeVar, cast, overload

__all__ = ["RateLimiter", "RetryError", "backoff_delays", "retry"]

P = ParamSpec("P")
R = TypeVar("R")

log = logging.getLogger(__name__)


class RetryError(Exception):
    """Raised when all attempts failed. ``__cause__`` is the last error."""

    def __init__(self, attempts: int, last: BaseException) -> None:
        super().__init__(f"Gave up after {attempts} attempts: {last!r}")
        self.attempts = attempts
        self.last = last


def backoff_delays(
    attempts: int,
    base: float = 0.5,
    factor: float = 2.0,
    max_delay: float = 30.0,
    jitter: float = 0.1,
) -> list[float]:
    """Delays to sleep *between* ``attempts`` tries (length ``attempts - 1``).

    ``jitter`` is a +/- fraction applied to each delay to avoid thundering herds.
    """
    delays = []
    for i in range(max(attempts - 1, 0)):
        delay = min(base * factor**i, max_delay)
        if jitter:
            delay *= 1 + random.uniform(-jitter, jitter)
        delays.append(max(delay, 0.0))
    return delays


@overload
def retry(func: Callable[P, R], /) -> Callable[P, R]: ...
@overload
def retry(
    *,
    attempts: int = ...,
    on: type[BaseException] | tuple[type[BaseException], ...] = ...,
    base: float = ...,
    factor: float = ...,
    max_delay: float = ...,
    jitter: float = ...,
    reraise: bool = ...,
    on_retry: Callable[[int, BaseException, float], Any] | None = ...,
) -> Callable[[Callable[P, R]], Callable[P, R]]: ...


def retry(
    func: Callable[..., Any] | None = None,
    /,
    *,
    attempts: int = 3,
    on: type[BaseException] | tuple[type[BaseException], ...] = Exception,
    base: float = 0.5,
    factor: float = 2.0,
    max_delay: float = 30.0,
    jitter: float = 0.1,
    reraise: bool = True,
    on_retry: Callable[[int, BaseException, float], Any] | None = None,
) -> Any:
    """Decorator: retry the wrapped (sync or async) function on ``on`` exceptions.

    ``reraise=True`` re-raises the original exception after the last attempt;
    ``reraise=False`` raises :class:`RetryError` instead.
    ``on_retry(attempt, exc, delay)`` is called before each sleep.
    """

    def decorate(fn: Callable[..., Any]) -> Callable[..., Any]:
        def _before_sleep(attempt: int, exc: BaseException, delay: float) -> None:
            log.warning(
                "retrying %s after %s (attempt %d/%d, sleep %.2fs)",
                fn.__qualname__,
                type(exc).__name__,
                attempt,
                attempts,
                delay,
            )
            if on_retry:
                on_retry(attempt, exc, delay)

        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                delays = backoff_delays(attempts, base, factor, max_delay, jitter)
                for attempt in range(1, attempts + 1):
                    try:
                        return await fn(*args, **kwargs)
                    except on as exc:
                        if attempt == attempts:
                            if reraise:
                                raise
                            raise RetryError(attempts, exc) from exc
                        delay = delays[attempt - 1]
                        _before_sleep(attempt, exc, delay)
                        await asyncio.sleep(delay)
                raise AssertionError("unreachable")

            return async_wrapper

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            delays = backoff_delays(attempts, base, factor, max_delay, jitter)
            for attempt in range(1, attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except on as exc:
                    if attempt == attempts:
                        if reraise:
                            raise
                        raise RetryError(attempts, exc) from exc
                    delay = delays[attempt - 1]
                    _before_sleep(attempt, exc, delay)
                    time.sleep(delay)
            raise AssertionError("unreachable")

        return wrapper

    if func is not None:
        return decorate(func)
    return decorate


class RateLimiter:
    """Token bucket: at most ``rate`` acquisitions per ``per`` seconds (with bursts).

    Usable as ``with limiter:`` (threads) or ``async with limiter:`` (asyncio),
    or via ``acquire()`` / ``await aacquire()``. Telegram, for example, allows
    roughly 30 messages/second globally and 20 messages/minute per group.
    """

    def __init__(self, rate: float, per: float = 1.0, burst: float | None = None) -> None:
        if rate <= 0 or per <= 0:
            raise ValueError("rate and per must be positive")
        self.capacity = float(burst if burst is not None else rate)
        self.fill_rate = rate / per  # tokens per second
        self._tokens = self.capacity
        self._updated = time.monotonic()
        self._lock = threading.Lock()
        self._alock: asyncio.Lock | None = None

    def _reserve(self) -> float:
        """Take one token; return how long the caller must wait for it."""
        with self._lock:
            now = time.monotonic()
            self._tokens = min(self.capacity, self._tokens + (now - self._updated) * self.fill_rate)
            self._updated = now
            self._tokens -= 1
            if self._tokens >= 0:
                return 0.0
            return -self._tokens / self.fill_rate

    def acquire(self) -> None:
        wait = self._reserve()
        if wait:
            time.sleep(wait)

    async def aacquire(self) -> None:
        if self._alock is None:
            self._alock = asyncio.Lock()
        async with self._alock:
            wait = self._reserve()
            if wait:
                await asyncio.sleep(wait)

    def __enter__(self) -> RateLimiter:
        self.acquire()
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    async def __aenter__(self) -> RateLimiter:
        await self.aacquire()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    def limit(self, fn: Callable[P, R]) -> Callable[P, R]:
        """Decorator form: ``@limiter.limit``."""
        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def awrapper(*args: Any, **kwargs: Any) -> Any:
                await self.aacquire()
                return await cast(Callable[..., Awaitable[Any]], fn)(*args, **kwargs)

            return cast(Callable[P, R], awrapper)

        @functools.wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            self.acquire()
            return fn(*args, **kwargs)

        return wrapper
