# CLAUDE.md

Guidance for AI coding assistants (Claude Code and others) working in this
repository or in any bot project built on it.

## What this repo is

`botkit` is a reusable Python library + project generator for freelance bot
work (Telegram/Bale bots, trading signal bots, booking/ticket watchers,
scrapers, data pipelines), with Persian/Jalali/Iran-specific helpers.
Projects built from it follow [docs/PROJECT_STANDARDS.md](docs/PROJECT_STANDARDS.md).

## Commands

```bash
pip install -e ".[dev]"          # install
make check                       # ruff lint + format check, mypy --strict, pytest + coverage
pytest tests/test_jalali.py -q   # one file
make demo                        # scaffold a project in /tmp and run its tests
```

All three checks must pass before you finish: `ruff check . && ruff format --check .`,
`mypy src`, `pytest`.

## Layout

```
src/botkit/
  config.py logs.py retry.py http.py telegram.py notify.py
  scheduler.py jalali.py persian.py validators.py storage.py health.py
  cli.py                      `botkit` command (new / healthcheck / jalali)
  templates/project/          files rendered by `botkit new`
tests/                        one test module per library module
examples/                     runnable usage examples
docs/                         standards and portfolio text
```

## Rules for library code

- Python 3.10+, `from __future__ import annotations`, full type hints, mypy strict.
- Runtime dependencies are only `httpx` and `tzdata`. Adding one needs a strong reason;
  prefer the standard library.
- Every public module: module docstring with a runnable example, explicit `__all__`.
- Anything that does I/O offers sync and async variants when bots commonly need both.
- Never raise from logging or notification paths in a way that can crash a bot loop.
- Never log secrets; extend `logs._SECRET_PATTERNS` if a new secret format appears.
- Tests never touch the network: use `httpx.MockTransport`, `tmp_path`, `monkeypatch`.
- Keep the public API stable; record changes in `CHANGELOG.md` and bump the version
  in both `pyproject.toml` and `src/botkit/__init__.py`.

## Rules for templates (`src/botkit/templates/project`)

- Placeholders are `__name__` tokens replaced by `cli.scaffold`: `__project_name__`,
  `__package_name__`, `__description__`, `__description_doc__`, `__author__`,
  `__github_user__`, `__year__`, `__botkit_dependency__`, `__wheel_packages__`,
  `__docker_git__`.
- Dotfiles are stored as `dot-<name>` (e.g. `dot-gitignore`, `dot-github/`).
- After changing templates run `pytest tests/test_health_cli.py`; it generates a
  vendored project and runs its tests, `--once` mode and the health check.
- Generated code must pass the generated project's own `ruff check` and `ruff format --check`.

## Conventions shared by every bot project

- Code, comments, docstrings, commit messages: **English**.
  User-facing bot messages may be Persian.
- Two READMEs: `README.md` (English, for GitHub/clients) and `README.fa.md`
  (Persian guide, RTL wrapped in `<div dir="rtl">`, code blocks outside the div).
  Every setting is documented in both.
- Settings are env vars with a project prefix (default `BOT_`), declared once in a
  typed `EnvSettings` dataclass, listed in `.env.example`.
- Inject dependencies (HTTP client, notifier, store, clock) so logic is testable.
- Store times in UTC; display in Asia/Tehran and Jalali.
- Normalize Persian input with `botkit.persian.normalize` before storing or comparing.
- Use `SQLiteStore.mark_seen` to make every alert idempotent.
- Commit style: imperative mood, short subject (`Add Bale support to notifier`).
