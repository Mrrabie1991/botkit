"""botkit: reusable building blocks for production-ready Python bots.

Modules (import what you need)::

    botkit.config      .env + typed settings from environment variables
    botkit.logs        console/JSON logging with secret redaction
    botkit.retry       @retry with backoff, RateLimiter (sync + async)
    botkit.http        HttpClient / AsyncHttpClient with retries and rate limits
    botkit.telegram    Telegram/Bale notifier, log handler, escaping helpers
    botkit.notify      Notifier protocol: Null/Log/Memory/Multi notifiers
    botkit.scheduler   asyncio scheduler: intervals, daily times, time windows
    botkit.jalali      Jalali (Shamsi) calendar
    botkit.persian     Persian digits, normalization, number formatting/words
    botkit.validators  Iranian mobile, national id, card, sheba, postal code
    botkit.storage     SQLite key/value, de-duplication, migrations
    botkit.health      heartbeat file for Docker health checks
"""

from .config import EnvSettings, load_dotenv
from .jalali import JalaliDate
from .logs import get_logger, setup_logging
from .retry import RateLimiter, retry
from .storage import SQLiteStore

__version__ = "0.1.0"

__all__ = [
    "EnvSettings",
    "JalaliDate",
    "RateLimiter",
    "SQLiteStore",
    "__version__",
    "get_logger",
    "load_dotenv",
    "retry",
    "setup_logging",
]
