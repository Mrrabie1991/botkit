# CLAUDE.md

Guidance for AI coding assistants working in this repository.

## Project

__description__

Built on **botkit** (shared toolkit). Prefer botkit helpers over new code:
config (`botkit.config`), logging (`botkit.logs`), retries/rate limits
(`botkit.retry`), HTTP (`botkit.http`), Telegram/Bale (`botkit.telegram`),
scheduling (`botkit.scheduler`), Jalali dates (`botkit.jalali`), Persian text
(`botkit.persian`), Iranian validators (`botkit.validators`), SQLite
(`botkit.storage`), health checks (`botkit.health`).

## Commands

- `pip install -e ".[dev]"` install
- `pytest` tests (must pass, no network access in tests)
- `ruff check . && ruff format --check .` lint
- `python -m __package_name__ --once` one cycle

## Rules

- Code, comments, docstrings, commit messages: English. User-facing bot messages may be Persian.
- Every setting is an env var with prefix `BOT_`, declared in `config.py`,
  listed in `.env.example`, and documented in BOTH `README.md` and `README.fa.md`.
- Never commit secrets or `.env`. Never log tokens (botkit's logging redacts common ones).
- Inject dependencies (HTTP client, notifier, store) so logic is testable with fakes.
- Network calls go through `botkit.http` (retries + timeouts); never bare `requests.get`.
- Times are timezone-aware; store UTC, display Tehran/Jalali.
- New behaviour needs a test. Keep functions small and typed.
