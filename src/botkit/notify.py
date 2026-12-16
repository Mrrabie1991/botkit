"""Notifier protocol and simple implementations.

Bot logic should depend on the :class:`Notifier` protocol, not on Telegram
directly. Tests inject :class:`MemoryNotifier`; backtests/dry runs use
:class:`NullNotifier`; production can fan out with :class:`MultiNotifier`.
:class:`botkit.telegram.TelegramNotifier` satisfies the protocol.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol, runtime_checkable

__all__ = ["LogNotifier", "MemoryNotifier", "MultiNotifier", "Notifier", "NullNotifier"]

log = logging.getLogger(__name__)


@runtime_checkable
class Notifier(Protocol):
    def send(self, text: str) -> Any: ...


class NullNotifier:
    """Drops every message."""

    def send(self, text: str) -> None:
        return None


class LogNotifier:
    """Writes messages to the log instead of sending them (dry-run mode)."""

    def __init__(self, level: int = logging.INFO) -> None:
        self.level = level

    def send(self, text: str) -> None:
        log.log(self.level, "notify: %s", text)


class MemoryNotifier:
    """Collects messages in ``.messages``; ideal for tests."""

    def __init__(self) -> None:
        self.messages: list[str] = []

    def send(self, text: str) -> None:
        self.messages.append(text)


class MultiNotifier:
    """Sends to several notifiers. One failing channel never blocks the others
    and never crashes the caller; failures are logged."""

    def __init__(self, *notifiers: Notifier) -> None:
        self.notifiers = list(notifiers)

    def send(self, text: str) -> None:
        for notifier in self.notifiers:
            try:
                notifier.send(text)
            except Exception:
                log.exception("notifier %s failed", type(notifier).__name__)
