"""Example: alert on Telegram when a crypto price crosses a threshold.

Shows most botkit modules working together in ~60 lines.

    BOT_TELEGRAM_TOKEN=... BOT_TELEGRAM_CHAT_ID=... python examples/price_alert.py
    (without a token, messages are only logged)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from botkit.config import EnvSettings, load_dotenv
from botkit.http import HttpClient
from botkit.jalali import format_jalali_datetime, tehran_now
from botkit.logs import setup_logging
from botkit.notify import LogNotifier, Notifier
from botkit.persian import format_number
from botkit.scheduler import Scheduler
from botkit.storage import SQLiteStore
from botkit.telegram import TelegramNotifier

log = logging.getLogger("price_alert")


@dataclass(frozen=True)
class Settings(EnvSettings):
    telegram_token: str = ""
    telegram_chat_id: str = ""
    symbols: list[str] = field(default_factory=lambda: ["BTCUSDT", "ETHUSDT"])
    threshold_pct: float = 2.0
    interval_seconds: float = 60


def main() -> None:
    load_dotenv()
    setup_logging()
    settings = Settings.from_env(prefix="BOT_")
    notifier: Notifier = (
        TelegramNotifier(settings.telegram_token, settings.telegram_chat_id)
        if settings.telegram_token
        else LogNotifier()
    )
    http = HttpClient(base_url="https://api.binance.com", rate_limit=(10, 1))
    db = SQLiteStore("data/price_alert.db")

    def check() -> None:
        for symbol in settings.symbols:
            price = float(http.get_json("/api/v3/ticker/price", params={"symbol": symbol})["price"])
            last = db.get(f"price:{symbol}")
            db.set(f"price:{symbol}", price)
            if last is None:
                continue
            change = (price - last) / last * 100
            if abs(change) >= settings.threshold_pct:
                arrow = "🔺" if change > 0 else "🔻"
                notifier.send(
                    f"{arrow} <b>{symbol}</b> {change:+.2f}%\n"
                    f"${format_number(price, persian=False, decimals=2)}\n"
                    f"<i>{format_jalali_datetime(tehran_now())}</i>"
                )

    scheduler = Scheduler()
    scheduler.every(settings.interval_seconds, check)
    scheduler.run()


if __name__ == "__main__":
    main()
