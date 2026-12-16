# Project standards

The standard every bot repository follows, whether it is a portfolio piece or a
client delivery. `botkit new` generates a repository that already meets it.

## 1. Repository layout

```
project-name/
├── .github/workflows/ci.yml   lint + tests (Python 3.10-3.13) + docker build
├── src/package_name/          application code (src layout)
│   ├── __main__.py            argparse CLI, `--once` for a single cycle
│   ├── config.py              typed settings from env vars
│   └── ...                    small, focused modules
├── tests/                     pytest, no network, fakes over mocks
├── docs/                      architecture notes, screenshots, portfolio text
├── examples/                  sample data, demo scripts
├── Dockerfile                 python:3.12-slim, non-root uid 1000, HEALTHCHECK
├── docker-compose.yml         restart: unless-stopped, ./data volume, log rotation
├── .env.example               every setting, with comments
├── .gitignore  .dockerignore
├── Makefile                   install / test / lint / format / run / docker-*
├── pyproject.toml             hatchling or setuptools, ruff + pytest config
├── LICENSE                    MIT for portfolio; client contract decides otherwise
├── CHANGELOG.md               for anything delivered in versions
├── README.md                  English
├── README.fa.md               Persian guide
└── CLAUDE.md                  rules for AI assistants
```

## 2. Code

- Python 3.10+, type hints everywhere, `ruff` (lint + format), line length 100-110.
- English identifiers, comments, docstrings and commits.
- No global state; pass dependencies in. Side effects at the edges (`__main__`).
- Network: timeouts always, retries with backoff, rate limits that respect the API.
- Errors in one item never stop the loop: log, count, continue.
- Every alert/action is idempotent (`mark_seen`), so restarts never duplicate work.
- Secrets only from env vars; never in code, logs, tests or git history.
- Simple bots: settings as `BOT_*` env vars. Larger configs (strategies, pipelines):
  a YAML/TOML file in git with `${SECRET}` placeholders, loaded by
  `botkit.config.load_config_file`, validated by a dataclass or pydantic model.
- Dry-run / paper mode for anything that spends money or books something.

## 3. Tests

- `pytest -q` passes offline in under a minute.
- Unit tests for logic, one integration test for the main cycle with fakes.
- Coverage target 80%+ for portfolio repos; show it in CI output.

## 4. README.md (English) sections

1. Title, one-line pitch, badges (CI, Python, license)
2. Features (bullets that a client understands)
3. How it works (small ASCII diagram)
4. Quick start (local + Docker)
5. Configuration table (every env var)
6. Project layout
7. Development (test/lint commands)
8. Screenshots or sample output when available
9. License

## 5. README.fa.md (Persian guide)

- Same sections, written for a Persian-speaking client or operator.
- Wrap prose in `<div dir="rtl">`; keep code blocks outside the div so they stay LTR.
- Add a "common problems" section (proxy, Telegram filtering, time zone).

## 6. Portfolio extras

- `docs/portfolio-pitch.md`: ready-to-paste English and Persian listing text
  (title, description, skills) for Ponisha, Karlancer, Upwork.
- `docs/images/`: screenshots, charts, a GIF of the bot working.
- Sample data in `examples/` so the project runs without real credentials.

## 7. Delivery checklist (client projects)

- [ ] `make lint test` green, CI green
- [ ] `.env.example` complete; no secret in the repo (`git log -p | grep -i token`)
- [ ] `docker compose up -d` works on a clean server; health check passes
- [ ] Logs are readable and contain no secrets
- [ ] Restart test: stop and start, no duplicate alerts
- [ ] Network failure test: unplug/block the API, bot recovers
- [ ] README.fa.md explains setup step by step for the client
- [ ] Version tag (`v1.0.0`) and CHANGELOG entry
- [ ] Handover: repository access, `.env` values sent privately, short demo video
