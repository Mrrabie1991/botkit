"""Structured logging on top of the standard library.

* Human-friendly colored console output for development.
* One-JSON-object-per-line output for production (Docker, Loki, ELK ...).
* Optional rotating log file.
* Secrets (Telegram bot tokens, ``password=...``) are masked automatically.
* Per-call context: ``log.info("order placed", extra={"symbol": "BTC"})``.

Example::

    from botkit.logs import setup_logging, get_logger

    setup_logging(level="INFO", json_format=False, log_file="logs/bot.log")
    log = get_logger(__name__)
    log.info("started", extra={"version": "1.0"})
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, ClassVar

__all__ = ["ConsoleFormatter", "JsonFormatter", "RedactingFilter", "get_logger", "setup_logging"]

# Attributes present on every LogRecord; anything else came from ``extra=``.
_RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime"}

_SECRET_PATTERNS = [
    # Telegram bot token: 123456789:AA...
    (re.compile(r"(?<!\d)\d{6,12}:[A-Za-z0-9_-]{30,}"), "<telegram-token>"),
    # key=value style secrets in URLs or messages
    (
        re.compile(r"(?i)\b(token|api[_-]?key|secret|password|passwd)=([^&\s]+)"),
        r"\1=***",
    ),
    # Authorization headers
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+"), r"\1***"),
]


def redact(text: str) -> str:
    """Mask well-known secret formats inside ``text``."""
    for pattern, repl in _SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def _extras(record: logging.LogRecord) -> dict[str, Any]:
    return {k: v for k, v in vars(record).items() if k not in _RESERVED and not k.startswith("_")}


class RedactingFilter(logging.Filter):
    """Masks secrets in the final message so they never reach a handler."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        cleaned = redact(message)
        if cleaned != message:
            record.msg, record.args = cleaned, None
        return True


class JsonFormatter(logging.Formatter):
    """Render each record as a single JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        payload.update(_extras(record))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class ConsoleFormatter(logging.Formatter):
    """Compact, optionally colored, single-line format with ``key=value`` extras."""

    COLORS: ClassVar[dict[str, str]] = {
        "DEBUG": "\033[37m",
        "INFO": "\033[36m",
        "WARNING": "\033[33m",
        "ERROR": "\033[31m",
        "CRITICAL": "\033[41m",
    }
    RESET = "\033[0m"

    def __init__(self, color: bool = True) -> None:
        super().__init__(datefmt="%H:%M:%S")
        self.color = color

    def format(self, record: logging.LogRecord) -> str:
        time = self.formatTime(record, self.datefmt)
        level = record.levelname
        if self.color:
            level = f"{self.COLORS.get(level, '')}{level:<8}{self.RESET}"
        else:
            level = f"{level:<8}"
        extras = " ".join(f"{k}={v!r}" for k, v in _extras(record).items())
        line = f"{time} {level} {record.name}: {record.getMessage()}"
        if extras:
            line += f"  {extras}"
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def setup_logging(
    level: str | int | None = None,
    *,
    json_format: bool | None = None,
    log_file: str | os.PathLike[str] | None = None,
    max_bytes: int = 5_000_000,
    backup_count: int = 3,
    quiet: tuple[str, ...] = ("httpx", "httpcore", "asyncio", "urllib3"),
) -> logging.Logger:
    """Configure the root logger once. Safe to call again (handlers are replaced).

    ``level`` and ``json_format`` default to the ``LOG_LEVEL`` / ``LOG_JSON``
    environment variables, so containers can switch format without code changes.
    """
    level = level or os.environ.get("LOG_LEVEL", "INFO")
    if json_format is None:
        json_format = os.environ.get("LOG_JSON", "").lower() in {"1", "true", "yes"}

    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    root.setLevel(level if isinstance(level, int) else level.upper())

    redactor = RedactingFilter()
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(
        JsonFormatter() if json_format else ConsoleFormatter(color=sys.stderr.isatty())
    )
    stream.addFilter(redactor)
    root.addHandler(stream)

    if log_file:
        path = Path(log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
        )
        file_handler.setFormatter(JsonFormatter())
        file_handler.addFilter(redactor)
        root.addHandler(file_handler)

    for name in quiet:
        logging.getLogger(name).setLevel(logging.WARNING)
    return root


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
