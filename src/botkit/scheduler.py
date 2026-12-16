"""A small asyncio job scheduler for long-running bots.

Covers what bots usually need without APScheduler/cron:

* run every N seconds (with jitter, optional time window and weekdays),
* run daily at fixed times in a timezone (default ``Asia/Tehran``),
* sync functions run in a worker thread, async functions on the loop,
* a crashing job is logged and retried next tick, never kills the bot,
* no overlapping runs of the same job,
* graceful shutdown on SIGINT/SIGTERM (Docker ``stop``).

Example::

    from botkit.scheduler import Scheduler

    sched = Scheduler(tz="Asia/Tehran")
    sched.every(60, check_tickets, jitter=5)
    sched.every(30, scan_market, window=("09:00", "12:30"), days={5, 6, 0, 1, 2})
    sched.daily("08:00", send_morning_report)
    sched.run()            # blocks until Ctrl+C / SIGTERM
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import logging
import random
import signal
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

__all__ = ["Job", "Scheduler", "parse_hhmm"]

log = logging.getLogger(__name__)

JobFunc = Callable[[], Any] | Callable[[], Awaitable[Any]]


def parse_hhmm(value: str | time) -> time:
    if isinstance(value, time):
        return value
    hour, _, minute = value.strip().partition(":")
    return time(int(hour), int(minute or 0))


@dataclass
class Job:
    name: str
    func: JobFunc
    interval: float | None = None  # seconds, for interval jobs
    at: tuple[time, ...] = ()  # for daily jobs
    jitter: float = 0.0
    window: tuple[time, time] | None = None
    days: frozenset[int] | None = None  # datetime.weekday(): Mon=0 ... Sun=6
    timeout: float | None = None
    runs: int = 0
    failures: int = 0
    last_error: str | None = None
    next_run: datetime | None = field(default=None, repr=False)
    _running: bool = field(default=False, repr=False)

    def allowed(self, moment: datetime) -> bool:
        """Whether the job may run at ``moment`` (weekday and time window)."""
        if self.days is not None and moment.weekday() not in self.days:
            return False
        if self.window is not None:
            start, end = self.window
            now = moment.time()
            if start <= end:
                return start <= now <= end
            return now >= start or now <= end  # window over midnight
        return True

    def compute_next(self, now: datetime) -> datetime:
        if self.interval is not None:
            delay = self.interval + (random.uniform(0, self.jitter) if self.jitter else 0)
            return now + timedelta(seconds=delay)
        candidates = []
        for day_offset in range(0, 8):
            day = (now + timedelta(days=day_offset)).date()
            for t in self.at:
                moment = datetime.combine(day, t, tzinfo=now.tzinfo)
                if moment > now and (self.days is None or moment.weekday() in self.days):
                    candidates.append(moment)
            if candidates:
                break
        if not candidates:
            raise ValueError(f"job {self.name} can never run (check days/at)")
        return min(candidates)


class Scheduler:
    def __init__(
        self,
        tz: str = "Asia/Tehran",
        *,
        on_error: Callable[[Job, BaseException], Any] | None = None,
        tick: float = 1.0,
    ) -> None:
        self.tz = ZoneInfo(tz)
        self.jobs: list[Job] = []
        self.on_error = on_error
        self.tick = tick
        self._stop: asyncio.Event | None = None
        self._tasks: set[asyncio.Task[Any]] = set()

    def now(self) -> datetime:
        return datetime.now(self.tz)

    # ------------------------------------------------------------------ API
    def every(
        self,
        seconds: float,
        func: JobFunc,
        *,
        name: str | None = None,
        jitter: float = 0.0,
        window: tuple[str | time, str | time] | None = None,
        days: Iterable[int] | None = None,
        run_immediately: bool = True,
        timeout: float | None = None,
    ) -> Job:
        """Run ``func`` every ``seconds`` (plus up to ``jitter`` random seconds)."""
        if seconds <= 0:
            raise ValueError("seconds must be positive")
        job = Job(
            name=name or getattr(func, "__name__", "job"),
            func=func,
            interval=seconds,
            jitter=jitter,
            window=(parse_hhmm(window[0]), parse_hhmm(window[1])) if window else None,
            days=frozenset(days) if days is not None else None,
            timeout=timeout,
        )
        job.next_run = self.now() if run_immediately else job.compute_next(self.now())
        self.jobs.append(job)
        return job

    def daily(
        self,
        at: str | time | Iterable[str | time],
        func: JobFunc,
        *,
        name: str | None = None,
        days: Iterable[int] | None = None,
        timeout: float | None = None,
    ) -> Job:
        """Run ``func`` every day at the given ``HH:MM`` time(s) in the scheduler tz."""
        times = (at,) if isinstance(at, str | time) else tuple(at)
        job = Job(
            name=name or getattr(func, "__name__", "job"),
            func=func,
            at=tuple(sorted(parse_hhmm(t) for t in times)),
            days=frozenset(days) if days is not None else None,
            timeout=timeout,
        )
        job.next_run = job.compute_next(self.now())
        self.jobs.append(job)
        return job

    def job(self, seconds: float, **kwargs: Any) -> Callable[[JobFunc], JobFunc]:
        """Decorator form of :meth:`every`."""

        def register(func: JobFunc) -> JobFunc:
            self.every(seconds, func, **kwargs)
            return func

        return register

    # -------------------------------------------------------------- running
    async def _execute(self, job: Job) -> None:
        job._running = True
        try:
            if inspect.iscoroutinefunction(job.func):
                coro = job.func()
            else:
                coro = asyncio.to_thread(job.func)
            await asyncio.wait_for(coro, timeout=job.timeout)
            job.runs += 1
            job.last_error = None
        except Exception as exc:
            job.failures += 1
            job.last_error = repr(exc)
            log.exception("job %s failed", job.name)
            if self.on_error:
                try:
                    result = self.on_error(job, exc)
                    if inspect.isawaitable(result):
                        await result
                except Exception:
                    log.exception("on_error handler failed")
        finally:
            job._running = False

    def _due(self, now: datetime) -> list[Job]:
        due = []
        for job in self.jobs:
            if job.next_run is None or job.next_run > now:
                continue
            job.next_run = job.compute_next(now)
            if job._running:
                log.debug("job %s still running, skipping this tick", job.name)
                continue
            if job.interval is not None and not job.allowed(now):
                continue
            due.append(job)
        return due

    async def run_async(self, *, install_signals: bool = True) -> None:
        self._stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        if install_signals:
            for sig in (signal.SIGINT, signal.SIGTERM):
                # Not supported on Windows or outside the main thread.
                with contextlib.suppress(NotImplementedError, RuntimeError):
                    loop.add_signal_handler(sig, self.stop)
        log.info("scheduler started with %d job(s), tz=%s", len(self.jobs), self.tz)
        while not self._stop.is_set():
            for job in self._due(self.now()):
                task = asyncio.create_task(self._execute(job), name=job.name)
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._stop.wait(), timeout=self.tick)
        if self._tasks:
            log.info("waiting for %d running job(s) to finish", len(self._tasks))
            await asyncio.gather(*self._tasks, return_exceptions=True)
        log.info("scheduler stopped")

    def run(self) -> None:
        """Blocking entry point. Ctrl+C / SIGTERM stops gracefully."""
        with contextlib.suppress(KeyboardInterrupt):
            asyncio.run(self.run_async())

    def stop(self) -> None:
        if self._stop is not None:
            self._stop.set()
