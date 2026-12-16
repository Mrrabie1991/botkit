"""SQLite storage helper for bots: key/value state, de-duplication and migrations.

SQLite is the right default for single-host bots: zero setup, one file to back
up, and with WAL mode it handles a scheduler + Telegram handler writing at once.

Example::

    from botkit.storage import SQLiteStore

    db = SQLiteStore("data/bot.db")
    db.set("last_price:BTC", 97_500.5)
    db.get("last_price:BTC")                     # 97500.5

    if db.mark_seen("signals", signal_id):       # True only the first time
        notify(signal)

    db.migrate([
        "CREATE TABLE trades (id INTEGER PRIMARY KEY, symbol TEXT, price REAL, ts TEXT)",
        "CREATE INDEX trades_symbol ON trades(symbol)",
    ])
    db.insert("INSERT INTO trades (symbol, price, ts) VALUES (?, ?, ?)", ("BTC", 1.0, "..."))
    rows = db.query("SELECT * FROM trades WHERE symbol = ?", ("BTC",))   # list[dict]
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

__all__ = ["SQLiteStore"]

_INTERNAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS botkit_kv (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    expires_at REAL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS botkit_seen (
    namespace TEXT NOT NULL,
    key       TEXT NOT NULL,
    seen_at   REAL NOT NULL,
    PRIMARY KEY (namespace, key)
);
"""


class SQLiteStore:
    """Thread-safe wrapper around one SQLite connection."""

    def __init__(self, path: str | os.PathLike[str] = "data/bot.db", *, timeout: float = 30.0):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(
            self.path, timeout=timeout, check_same_thread=False, isolation_level=None
        )
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(_INTERNAL_SCHEMA)

    # ------------------------------------------------------------------ SQL
    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """``with db.transaction() as conn: ...`` commits or rolls back atomically."""
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            else:
                self.conn.execute("COMMIT")

    def execute(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> int:
        """Run a write statement; returns the number of affected rows."""
        with self._lock:
            return self.conn.execute(sql, params).rowcount

    def insert(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> int:
        """Run an ``INSERT``; returns the new row id."""
        with self._lock:
            return int(self.conn.execute(sql, params).lastrowid or 0)

    def executemany(self, sql: str, rows: Iterable[Sequence[Any] | dict[str, Any]]) -> int:
        with self.transaction() as conn:
            return conn.executemany(sql, rows).rowcount

    def query(self, sql: str, params: Sequence[Any] | dict[str, Any] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self.conn.execute(sql, params).fetchall()]

    def query_one(
        self, sql: str, params: Sequence[Any] | dict[str, Any] = ()
    ) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def migrate(self, steps: Sequence[str]) -> int:
        """Apply schema steps not yet applied (tracked by ``PRAGMA user_version``).

        Only ever *append* to ``steps``; never edit an applied step.
        Returns the number of steps applied now.
        """
        with self._lock:
            current = self.conn.execute("PRAGMA user_version").fetchone()[0]
            pending = list(enumerate(steps))[current:]
            for index, sql in pending:
                body = sql.strip().rstrip(";")
                script = f"BEGIN;\n{body};\nPRAGMA user_version = {index + 1};\nCOMMIT;"
                try:
                    self.conn.executescript(script)
                except BaseException:
                    if self.conn.in_transaction:
                        self.conn.execute("ROLLBACK")
                    raise
            return len(pending)

    # ------------------------------------------------------------ key/value
    def set(self, key: str, value: Any, *, ttl: float | None = None) -> None:
        """Store any JSON-serializable value; ``ttl`` in seconds."""
        now = time.time()
        self.execute(
            "INSERT INTO botkit_kv (key, value, expires_at, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
            "expires_at=excluded.expires_at, updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), now + ttl if ttl else None, now),
        )

    def get(self, key: str, default: Any = None) -> Any:
        row = self.query_one("SELECT value, expires_at FROM botkit_kv WHERE key = ?", (key,))
        if row is None:
            return default
        if row["expires_at"] is not None and row["expires_at"] < time.time():
            self.delete(key)
            return default
        return json.loads(row["value"])

    def delete(self, key: str) -> bool:
        return self.execute("DELETE FROM botkit_kv WHERE key = ?", (key,)) > 0

    def keys(self, prefix: str = "") -> list[str]:
        rows = self.query(
            "SELECT key FROM botkit_kv WHERE key LIKE ? ESCAPE '\\' "
            "AND (expires_at IS NULL OR expires_at >= ?) ORDER BY key",
            (_like_prefix(prefix), time.time()),
        )
        return [r["key"] for r in rows]

    def incr(self, key: str, amount: int = 1) -> int:
        with self.transaction():
            value = int(self.get(key, 0)) + amount
            self.set(key, value)
            return value

    # --------------------------------------------------------- de-duplication
    def mark_seen(self, namespace: str, key: str | int) -> bool:
        """Record ``key``; return True if it is new (i.e. you should act on it)."""
        with self._lock:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO botkit_seen (namespace, key, seen_at) VALUES (?, ?, ?)",
                (namespace, str(key), time.time()),
            )
            return cur.rowcount == 1

    def is_seen(self, namespace: str, key: str | int) -> bool:
        return (
            self.query_one(
                "SELECT 1 FROM botkit_seen WHERE namespace = ? AND key = ?", (namespace, str(key))
            )
            is not None
        )

    def purge_seen(self, older_than: float, namespace: str | None = None) -> int:
        """Forget keys seen more than ``older_than`` seconds ago."""
        cutoff = time.time() - older_than
        if namespace is None:
            return self.execute("DELETE FROM botkit_seen WHERE seen_at < ?", (cutoff,))
        return self.execute(
            "DELETE FROM botkit_seen WHERE namespace = ? AND seen_at < ?", (namespace, cutoff)
        )

    def purge_expired(self) -> int:
        return self.execute(
            "DELETE FROM botkit_kv WHERE expires_at IS NOT NULL AND expires_at < ?", (time.time(),)
        )

    # ------------------------------------------------------------- lifecycle
    def close(self) -> None:
        with self._lock:
            self.conn.close()

    def __enter__(self) -> SQLiteStore:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _like_prefix(prefix: str) -> str:
    escaped = prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return escaped + "%"
