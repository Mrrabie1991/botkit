import asyncio
from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest

from botkit.scheduler import Job, Scheduler, parse_hhmm

TZ = ZoneInfo("Asia/Tehran")


def test_parse_hhmm() -> None:
    assert parse_hhmm("9:05") == time(9, 5)
    assert parse_hhmm("13") == time(13, 0)


def test_window_and_days() -> None:
    job = Job("j", lambda: None, interval=1, window=(time(9), time(12, 30)), days=frozenset({5}))
    saturday_10 = datetime(2024, 3, 23, 10, 0, tzinfo=TZ)  # Saturday -> weekday() == 5
    assert job.allowed(saturday_10)
    assert not job.allowed(saturday_10.replace(hour=13))
    assert not job.allowed(datetime(2024, 3, 24, 10, 0, tzinfo=TZ))


def test_window_over_midnight() -> None:
    job = Job("j", lambda: None, interval=1, window=(time(22), time(2)))
    assert job.allowed(datetime(2024, 1, 1, 23, tzinfo=TZ))
    assert job.allowed(datetime(2024, 1, 1, 1, tzinfo=TZ))
    assert not job.allowed(datetime(2024, 1, 1, 12, tzinfo=TZ))


def test_daily_next_run() -> None:
    job = Job("j", lambda: None, at=(time(8), time(20)))
    now = datetime(2024, 1, 1, 9, 0, tzinfo=TZ)
    assert job.compute_next(now) == datetime(2024, 1, 1, 20, 0, tzinfo=TZ)
    late = datetime(2024, 1, 1, 21, 0, tzinfo=TZ)
    assert job.compute_next(late) == datetime(2024, 1, 2, 8, 0, tzinfo=TZ)


def test_daily_respects_days() -> None:
    job = Job("j", lambda: None, at=(time(8),), days=frozenset({4}))  # Fridays only
    now = datetime(2024, 1, 1, 9, 0, tzinfo=TZ)  # Monday
    assert job.compute_next(now) == datetime(2024, 1, 5, 8, 0, tzinfo=TZ)


def test_scheduler_runs_sync_and_async_jobs_and_survives_errors() -> None:
    sched = Scheduler(tick=0.01)
    counts = {"sync": 0, "async": 0, "bad": 0}
    errors: list[str] = []
    sched.on_error = lambda job, exc: errors.append(job.name)

    def sync_job() -> None:
        counts["sync"] += 1

    async def async_job() -> None:
        counts["async"] += 1

    def bad_job() -> None:
        counts["bad"] += 1
        raise RuntimeError("boom")

    sched.every(0.05, sync_job)
    sched.every(0.05, async_job)
    bad = sched.every(0.05, bad_job)

    async def run() -> None:
        task = asyncio.create_task(sched.run_async(install_signals=False))
        await asyncio.sleep(0.3)
        sched.stop()
        await task

    asyncio.run(run())
    assert counts["sync"] >= 3
    assert counts["async"] >= 3
    assert counts["bad"] >= 3
    assert bad.failures == counts["bad"]
    assert errors and errors[0] == "bad_job"


def test_no_overlapping_runs() -> None:
    sched = Scheduler(tick=0.01)
    active = {"now": 0, "max": 0}

    async def slow() -> None:
        active["now"] += 1
        active["max"] = max(active["max"], active["now"])
        await asyncio.sleep(0.1)
        active["now"] -= 1

    sched.every(0.01, slow)

    async def run() -> None:
        task = asyncio.create_task(sched.run_async(install_signals=False))
        await asyncio.sleep(0.25)
        sched.stop()
        await task

    asyncio.run(run())
    assert active["max"] == 1


def test_timeout_counts_as_failure() -> None:
    sched = Scheduler(tick=0.01)

    async def hang() -> None:
        await asyncio.sleep(10)

    job = sched.every(100, hang, timeout=0.05)

    async def run() -> None:
        task = asyncio.create_task(sched.run_async(install_signals=False))
        await asyncio.sleep(0.15)
        sched.stop()
        await task

    asyncio.run(run())
    assert job.failures == 1


def test_invalid_interval() -> None:
    with pytest.raises(ValueError):
        Scheduler().every(0, lambda: None)
