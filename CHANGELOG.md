# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/) and the
project uses [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-16

### Added
- `config`: `.env` loader, typed `EnvSettings` dataclass mixin, `load_config_file`
  (YAML/TOML/JSON) and `expand_env` for `${VAR:-default}` placeholders.
- `logs`: console/JSON logging with automatic secret redaction and rotating files.
- `retry`: `@retry` with exponential backoff and jitter, token-bucket `RateLimiter` (sync + async).
- `http`: `HttpClient` / `AsyncHttpClient` with retries, `Retry-After`, rate limits and proxy.
- `telegram`: Telegram/Bale notifier (sync + async), message splitting, flood control,
  escaping helpers and `TelegramLogHandler`.
- `notify`: `Notifier` protocol with Null/Log/Memory/Multi implementations.
- `scheduler`: asyncio scheduler with intervals, daily times, time windows, weekdays,
  timeouts and graceful shutdown.
- `jalali`: dependency-free Jalali calendar with parsing, formatting and arithmetic.
- `persian`: digit conversion, text normalization, number parsing/formatting, number to words.
- `validators`: Iranian mobile, national id, bank card, Sheba and postal code.
- `storage`: SQLite key/value with TTL, de-duplication and migrations.
- `health`: heartbeat file and `botkit healthcheck` for Docker.
- `botkit new`: project scaffold (README.md + README.fa.md, CLAUDE.md, Docker, CI, tests).
