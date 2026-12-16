import sqlite3
import threading
import time
from pathlib import Path

import pytest

from botkit.storage import SQLiteStore


@pytest.fixture
def db(tmp_path: Path):
    store = SQLiteStore(tmp_path / "sub" / "bot.db")
    yield store
    store.close()


def test_kv_roundtrip_unicode(db: SQLiteStore) -> None:
    db.set("user:1", {"name": "علی", "tags": [1, 2]})
    assert db.get("user:1") == {"name": "علی", "tags": [1, 2]}
    assert db.get("missing", "d") == "d"
    assert db.delete("user:1")
    assert not db.delete("user:1")


def test_ttl(db: SQLiteStore, monkeypatch: pytest.MonkeyPatch) -> None:
    db.set("tmp", 1, ttl=10)
    assert db.get("tmp") == 1
    real = time.time
    monkeypatch.setattr("botkit.storage.time.time", lambda: real() + 11)
    assert db.get("tmp") is None
    assert db.keys() == []


def test_keys_prefix_escapes_wildcards(db: SQLiteStore) -> None:
    db.set("a_1", 1)
    db.set("ab1", 2)
    db.set("b", 3)
    assert db.keys("a_") == ["a_1"]


def test_incr_is_thread_safe(db: SQLiteStore) -> None:
    def work() -> None:
        for _ in range(50):
            db.incr("counter")

    threads = [threading.Thread(target=work) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert db.get("counter") == 200


def test_mark_seen(db: SQLiteStore) -> None:
    assert db.mark_seen("orders", 1)
    assert not db.mark_seen("orders", "1")
    assert db.mark_seen("other", 1)
    assert db.is_seen("orders", 1)
    assert db.purge_seen(older_than=-1, namespace="orders") == 1
    assert not db.is_seen("orders", 1)


def test_migrations_are_incremental(db: SQLiteStore) -> None:
    steps = ["CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)"]
    assert db.migrate(steps) == 1
    assert db.migrate(steps) == 0
    steps.append("ALTER TABLE t ADD COLUMN price REAL; CREATE INDEX t_name ON t(name);")
    assert db.migrate(steps) == 1
    rowid = db.insert("INSERT INTO t (name, price) VALUES (?, ?)", ("x", 1.5))
    assert rowid == 1
    assert db.query("SELECT name, price FROM t") == [{"name": "x", "price": 1.5}]
    assert db.query_one("SELECT * FROM t WHERE id = ?", (99,)) is None


def test_failed_migration_rolls_back(db: SQLiteStore) -> None:
    with pytest.raises(sqlite3.OperationalError):
        db.migrate(["CREATE TABLE ok1 (id INTEGER); CREATE TABLE broken ("])
    assert db.query_one("SELECT name FROM sqlite_master WHERE name = 'ok1'") is None
    assert db.query_one("PRAGMA user_version")["user_version"] == 0


def test_transaction_rollback(db: SQLiteStore) -> None:
    db.migrate(["CREATE TABLE t (id INTEGER)"])
    with pytest.raises(RuntimeError), db.transaction() as conn:
        conn.execute("INSERT INTO t VALUES (1)")
        raise RuntimeError
    assert db.query("SELECT * FROM t") == []
    assert db.executemany("INSERT INTO t VALUES (?)", [(1,), (2,)]) == 2
