# botkit

> Batteries-included toolkit for building production-ready Python bots,
> with first-class support for Persian text, the Jalali calendar and Iranian services.

[![CI](https://github.com/Mrrabie1991/botkit/actions/workflows/ci.yml/badge.svg)](https://github.com/Mrrabie1991/botkit/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Coverage](https://img.shields.io/badge/coverage-88%25-brightgreen)
![Typed](https://img.shields.io/badge/mypy-strict-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**English** | [فارسی](README.fa.md)

Every bot project (trading signals, ticket watchers, scrapers, Telegram
notifiers, data pipelines) needs the same plumbing: settings from env vars,
logs that don't leak tokens, retries, rate limits, a scheduler, a place to
remember what was already sent. `botkit` is that plumbing, tested once and reused
everywhere, plus a generator that creates a complete, deployable repository in
one command.

## Highlights

| Module | What it gives you |
|---|---|
| `botkit.config` | `.env` loading, typed settings dataclasses, YAML/TOML/JSON files with `${VAR:-default}` placeholders |
| `botkit.logs` | Colored console or JSON logs, rotating files, **automatic secret redaction** |
| `botkit.retry` | `@retry` with exponential backoff + jitter, token-bucket `RateLimiter` (sync and async) |
| `botkit.http` | `HttpClient` / `AsyncHttpClient`: retries on 429/5xx, `Retry-After`, rate limits, proxy |
| `botkit.telegram` | Telegram **and Bale** notifier: long-message splitting, flood control, files, log handler |
| `botkit.notify` | `Notifier` protocol with Null / Log / Memory / Multi implementations |
| `botkit.scheduler` | Intervals, daily times, **time windows and weekdays** (e.g. market hours), timeouts, graceful shutdown |
| `botkit.jalali` | Dependency-free Jalali (Shamsi) calendar: convert, parse, format, arithmetic |
| `botkit.persian` | Persian/Arabic digits, text normalization, half-spaces, number parsing, **number to words** |
| `botkit.validators` | Iranian mobile, national id (کد ملی), bank card, Sheba, postal code |
| `botkit.storage` | SQLite key/value with TTL, **"seen" de-duplication**, schema migrations |
| `botkit.health` | Heartbeat file + `botkit healthcheck` for Docker `HEALTHCHECK` |
| `botkit new` | Scaffold a full project: README.md + README.fa.md, CLAUDE.md, Docker, CI, tests |

Only two runtime dependencies: `httpx` and `tzdata` (PyYAML optional: `botkit[yaml]`).

## Install

```bash
pip install "botkit @ git+https://github.com/Mrrabie1991/botkit.git@v0.1.0"
# or, for development
git clone https://github.com/Mrrabie1991/botkit.git && cd botkit && pip install -e ".[dev]"
```

## Create a new bot in one command

```bash
botkit new train-ticket-watcher -d "Watches train capacity and alerts on Telegram"
cd train-ticket-watcher
cp .env.example .env
pip install -e ".[dev]" && pytest
python -m train_ticket_watcher --once
docker compose up -d
```

The generated project:

```
train-ticket-watcher/
├── .github/workflows/ci.yml    lint + tests on Python 3.10-3.13, Docker build
├── src/train_ticket_watcher/
│   ├── __main__.py             CLI + scheduler wiring (--once for a single run)
│   ├── config.py               typed settings (BOT_* env vars)
│   └── bot.py                  fetch -> de-duplicate -> notify, fully injectable
├── tests/                      pytest suite, no network needed
├── Dockerfile                  slim, non-root, health check, JSON logs
├── docker-compose.yml          restart policy, data volume, log rotation
├── .env.example  Makefile  LICENSE
├── README.md  README.fa.md     English + Persian docs
└── CLAUDE.md                   conventions for AI coding assistants
```

Use `--vendor` to copy botkit into the project, so a client receives a
self-contained repository with no external dependency on this one.

## Quick tour

```python
from dataclasses import dataclass, field

from botkit.config import EnvSettings, load_dotenv
from botkit.logs import setup_logging, get_logger
from botkit.http import HttpClient
from botkit.telegram import TelegramNotifier, html_escape
from botkit.scheduler import Scheduler
from botkit.storage import SQLiteStore


@dataclass(frozen=True)
class Settings(EnvSettings):
    telegram_token: str
    telegram_chat_id: int
    symbols: list[str] = field(default_factory=lambda: ["BTCUSDT"])
    interval_seconds: float = 30


load_dotenv()
setup_logging()                                  # LOG_JSON=true in production
settings = Settings.from_env(prefix="BOT_")      # BOT_TELEGRAM_TOKEN, ...
log = get_logger("bot")

http = HttpClient(base_url="https://api.example.com", rate_limit=(5, 1))
tg = TelegramNotifier(settings.telegram_token, settings.telegram_chat_id)
db = SQLiteStore("data/bot.db")


def check() -> None:
    for signal in http.get_json("/signals"):
        if db.mark_seen("signals", signal["id"]):        # never alert twice
            tg.send(f"<b>{html_escape(signal['symbol'])}</b> {signal['side']}")


sched = Scheduler(tz="Asia/Tehran")
sched.every(settings.interval_seconds, check, jitter=3)
sched.every(60, check, window=("09:00", "12:30"), days={5, 6, 0, 1, 2})  # Sat-Wed market hours
sched.daily("08:00", lambda: tg.send("Good morning ☀️"))
sched.run()                                       # Ctrl+C / docker stop = graceful
```

### Persian and Jalali

```python
from botkit.jalali import JalaliDate, format_jalali_datetime
from botkit.persian import normalize, parse_number, format_price, number_to_words
from botkit.validators import normalize_mobile, is_valid_national_id

JalaliDate.today()                                   # JalaliDate(year=1405, month=9, day=25)
JalaliDate.parse("۱۴۰۳/۰۱/۱۵").strftime("%A %-d %B %Y", persian_digits=True)
# 'چهارشنبه ۱۵ فروردین ۱۴۰۳'

normalize("كتاب هاي علمي")            # 'کتاب‌های علمی'  (Arabic letters fixed, half-space added)
parse_number("قیمت: ۱٬۲۵۰٫۵ تومان")   # 1250.5
format_price(1_250_000)                # '۱٬۲۵۰٬۰۰۰ تومان'
number_to_words(1_250_000)             # 'یک میلیون و دویست و پنجاه هزار'
normalize_mobile("+98 912 123 4567")   # '09121234567'
```

### Resilience

```python
from botkit.retry import retry, RateLimiter

@retry(attempts=5, on=(TimeoutError, ConnectionError), max_delay=20)
async def place_order(...): ...

limiter = RateLimiter(rate=20, per=60)     # Telegram: ~20 msgs/minute per group
async with limiter:
    await tg.send(...)
```

### Logs that are safe to share

```python
setup_logging(log_file="logs/bot.log")
log.info("calling https://api.telegram.org/bot123456789:AAE.../sendMessage")
# 12:00:01 INFO bot: calling https://api.telegram.org/bot<telegram-token>/sendMessage
```

## CLI

```bash
botkit new NAME [-d DESCRIPTION] [--vendor] [--dir DIR] [--no-git]
botkit healthcheck --file data/heartbeat --max-age 300   # exit 1 if stale
botkit jalali                     # today in Jalali and Gregorian
botkit jalali 2024-03-20          # 1403/01/01
botkit jalali 1403/01/01          # 2024-03-20
```

## Development

```bash
make install     # editable install with dev tools
make check       # ruff + mypy --strict + pytest with coverage
make demo        # scaffold a project in /tmp and run its tests
```

Conventions for contributors and AI assistants are in [CLAUDE.md](CLAUDE.md);
the standard every bot repository follows is in
[docs/PROJECT_STANDARDS.md](docs/PROJECT_STANDARDS.md).

## License

MIT © Mohammad Reza
