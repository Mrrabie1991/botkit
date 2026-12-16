import asyncio
import time

import pytest

from botkit.retry import RateLimiter, RetryError, backoff_delays, retry


def test_backoff_delays_grow_and_cap() -> None:
    assert backoff_delays(4, base=1, factor=2, max_delay=3, jitter=0) == [1, 2, 3]
    assert backoff_delays(1) == []


def test_retry_succeeds_after_failures() -> None:
    calls = []

    @retry(attempts=3, base=0, jitter=0, on=ValueError)
    def flaky() -> str:
        calls.append(1)
        if len(calls) < 3:
            raise ValueError("boom")
        return "ok"

    assert flaky() == "ok"
    assert len(calls) == 3


def test_retry_reraises_original_by_default() -> None:
    @retry(attempts=2, base=0)
    def always() -> None:
        raise KeyError("x")

    with pytest.raises(KeyError):
        always()


def test_retry_error_mode_and_filter() -> None:
    @retry(attempts=2, base=0, reraise=False)
    def always() -> None:
        raise ValueError("x")

    with pytest.raises(RetryError) as info:
        always()
    assert isinstance(info.value.__cause__, ValueError)

    @retry(attempts=5, base=0, on=ValueError)
    def other() -> None:
        raise TypeError

    with pytest.raises(TypeError):
        other()


def test_retry_async_and_bare_decorator() -> None:
    calls = []

    @retry
    async def flaky() -> int:
        calls.append(1)
        if len(calls) == 1:
            raise ConnectionError
        return 5

    # default base delay is 0.5s; keep test fast by patching sleep
    async def run() -> int:
        original = asyncio.sleep

        async def fast_sleep(_: float) -> None:
            await original(0)

        asyncio.sleep = fast_sleep  # type: ignore[assignment]
        try:
            return await flaky()
        finally:
            asyncio.sleep = original  # type: ignore[assignment]

    assert asyncio.run(run()) == 5


def test_rate_limiter_sync() -> None:
    limiter = RateLimiter(rate=10, per=1, burst=2)
    start = time.monotonic()
    for _ in range(4):  # 2 burst + 2 at 10/s -> ~0.2s
        limiter.acquire()
    elapsed = time.monotonic() - start
    assert 0.15 <= elapsed < 0.6


def test_rate_limiter_async_and_decorator() -> None:
    limiter = RateLimiter(rate=20, per=1, burst=1)

    @limiter.limit
    async def work() -> int:
        return 1

    async def run() -> float:
        start = time.monotonic()
        await asyncio.gather(*(work() for _ in range(3)))
        return time.monotonic() - start

    assert 0.08 <= asyncio.run(run()) < 0.5


def test_rate_limiter_validation() -> None:
    with pytest.raises(ValueError):
        RateLimiter(0)
