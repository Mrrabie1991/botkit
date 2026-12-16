# How the portfolio repositories map to botkit

The four portfolio projects were written as standalone repositories (so each can
be reviewed on its own), and each one re-implements some shared plumbing. This
table shows which botkit module replaces which local code, so a future version
(or a client fork) can switch to botkit and delete duplicated code.

| Shared concern | signal-trading-bot | seatwatch | flowbridge | tse-scanner-bot | botkit |
|---|---|---|---|---|---|
| `.env` + `${VAR:-default}` config files | `config.py` (YAML) | `config.py` (TOML) | `config.py` (YAML) | `config.py` | `botkit.config.load_config_file`, `expand_env`, `load_dotenv` |
| Logging setup | `cli.py` | `cli.py` | `logging_setup.py` | `__main__.py` | `botkit.logs.setup_logging` (+ secret redaction) |
| Notifier protocol, Null/Memory notifiers | `notifiers/` | `notifiers/base.py` | `reporting/notifiers.py` | `bot/` | `botkit.notify` |
| Telegram sending | `notifiers/` | `notifiers/telegram.py` | `reporting/notifiers.py` | python-telegram-bot | `botkit.telegram` (also Bale) |
| Rate limiting | - | `ratelimit.py` | - | - | `botkit.retry.RateLimiter` |
| Retries / resilient HTTP | - | `adapters/`, `watcher.py` | `connectors/rest_api.py` | - | `botkit.http`, `botkit.retry` |
| Scheduler | `runner.py` | `watcher.py` loop | `scheduler.py` | python-telegram-bot job queue | `botkit.scheduler` |
| Market hours (Sat-Wed 09:00-12:30) | - | - | - | `utils/market_hours.py` | `Scheduler.every(window=..., days=...)` |
| Jalali dates | - | - | - | `utils/jalali.py` | `botkit.jalali` (verified identical output 1900-2200) |
| Persian digits / normalization | - | - | - | `utils/text.py` | `botkit.persian` |
| SQLite state / de-duplication | - | - | `connectors/sql.py` | `storage.py` | `botkit.storage.SQLiteStore` |
| Docker health check | HTTP `/health` | - | - | import check | `botkit.health` + `botkit healthcheck` |

Shared conventions all five repositories already follow: `src/` layout, Python
3.10+, ruff, pytest, MIT license, `python:3.12-slim` non-root Docker image,
`Makefile`, GitHub Actions CI on Python 3.10-3.13, `README.md` + `README.fa.md`,
`docs/portfolio-pitch.md`.

## Migration recipe for an existing repo

1. Add `"botkit @ git+https://github.com/Mrrabie1991/botkit.git@v0.1.0"` to dependencies
   (and `[tool.hatch.metadata] allow-direct-references = true` with hatchling).
2. Replace one concern at a time, keeping the repo's public behaviour and tests green.
3. Delete the local module once nothing imports it.
