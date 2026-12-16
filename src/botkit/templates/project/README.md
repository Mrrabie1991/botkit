# __project_name__

> __description__

[![CI](https://github.com/__github_user__/__project_name__/actions/workflows/ci.yml/badge.svg)](https://github.com/__github_user__/__project_name__/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**English** | [فارسی](README.fa.md)

## Features

- Runs 24/7 with a built-in scheduler and graceful shutdown
- Telegram (or Bale) notifications, with flood-control handling
- No duplicate alerts: every item is de-duplicated in SQLite
- Retries with backoff for flaky networks, optional proxy
- Jalali dates and Persian digits in messages
- Docker image with health check, structured JSON logs
- Tests and CI on every push

## How it works

```
 scheduler ──every N s──▶ Bot.tick()
                            │
                            ├─ fetch()      data source (HTTP / API / scraper)
                            ├─ mark_seen()  SQLite de-duplication
                            ├─ notify()     Telegram / Bale
                            └─ heartbeat    Docker health check
```

## Quick start

```bash
git clone https://github.com/__github_user__/__project_name__.git
cd __project_name__
cp .env.example .env          # fill in your values
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m __package_name__ --once   # single run
python -m __package_name__          # run forever
```

### With Docker

```bash
cp .env.example .env
docker compose up -d
docker compose logs -f
```

## Configuration

All settings are environment variables (see `.env.example`).

| Variable | Default | Description |
|---|---|---|
| `BOT_TELEGRAM_TOKEN` | empty | Bot token from @BotFather (empty = log only) |
| `BOT_TELEGRAM_CHAT_ID` | empty | Target chat/channel id |
| `BOT_TELEGRAM_API_BASE` | `https://api.telegram.org` | Use `https://tapi.bale.ai` for Bale |
| `BOT_INTERVAL_SECONDS` | `60` | Seconds between cycles |
| `BOT_TIMEZONE` | `Asia/Tehran` | Scheduler timezone |
| `BOT_DB_PATH` | `data/bot.db` | SQLite database |
| `BOT_HTTP_PROXY` | none | e.g. `socks5://127.0.0.1:1080` |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` ... |
| `LOG_JSON` | `false` | JSON log lines (on by default in Docker) |

## Project layout

```
src/__package_name__/
  __main__.py   CLI entry point and scheduler wiring
  config.py     typed settings from environment variables
  bot.py        core logic: fetch -> de-duplicate -> notify
tests/          pytest suite (no network needed)
```

## Development

```bash
make test     # run tests
make lint     # ruff lint + format check
make format   # auto-fix
```

Built with [botkit](https://github.com/__github_user__/botkit).

## License

MIT
