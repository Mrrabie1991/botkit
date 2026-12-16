"""Core bot logic.

``Bot.tick()`` is one unit of work (fetch -> decide -> notify). It is called by
the scheduler every ``interval_seconds``. Keep it free of global state so it is
easy to test: dependencies (HTTP client, notifier, store) are injected.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from botkit.health import Heartbeat
from botkit.http import HttpClient
from botkit.jalali import format_jalali_datetime
from botkit.notify import LogNotifier, Notifier
from botkit.storage import SQLiteStore
from botkit.telegram import TelegramNotifier, html_escape

from .config import Settings

log = logging.getLogger(__name__)


class Bot:
    def __init__(
        self,
        settings: Settings,
        *,
        http: HttpClient | None = None,
        store: SQLiteStore | None = None,
        notifier: Notifier | None = None,
    ) -> None:
        self.settings = settings
        self.http = http or HttpClient(proxy=settings.http_proxy)
        self.store = store or SQLiteStore(settings.db_path)
        self.notifier: Notifier = notifier or self._default_notifier(settings)
        self.heartbeat = Heartbeat(settings.heartbeat_path)

    @staticmethod
    def _default_notifier(settings: Settings) -> Notifier:
        if not settings.telegram_enabled:
            return LogNotifier()  # no token configured: just log the messages
        return TelegramNotifier(
            settings.telegram_token,
            settings.telegram_chat_id,
            api_base=settings.telegram_api_base,
            proxy=settings.http_proxy,
        )

    # ------------------------------------------------------------------ work
    def fetch(self) -> list[dict[str, Any]]:
        """Fetch raw items from the data source. Replace with real logic."""
        return []

    def tick(self) -> int:
        """Run one cycle. Returns how many new items were processed."""
        new = 0
        for item in self.fetch():
            if self.store.mark_seen("items", item["id"]):
                self.notify(item)
                new += 1
        self.heartbeat.beat(new=new)
        log.info("tick done", extra={"new": new})
        return new

    def notify(self, item: dict[str, Any]) -> None:
        text = (
            f"<b>New item</b>\n{html_escape(item.get('title', item['id']))}\n"
            f"<i>{format_jalali_datetime(datetime.now(timezone.utc))}</i>"
        )
        self.notifier.send(text)

    def close(self) -> None:
        self.http.close()
        self.store.close()
        close = getattr(self.notifier, "close", None)
        if callable(close):
            close()
