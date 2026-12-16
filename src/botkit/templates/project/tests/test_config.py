from pathlib import Path

from __package_name__.config import ENV_PREFIX, Settings


def test_defaults() -> None:
    settings = Settings.from_env(prefix=ENV_PREFIX, environ={})
    assert settings.interval_seconds == 60.0
    assert not settings.telegram_enabled


def test_from_env() -> None:
    settings = Settings.from_env(
        prefix=ENV_PREFIX,
        environ={
            "BOT_TELEGRAM_TOKEN": "1:x",
            "BOT_TELEGRAM_CHAT_ID": "42",
            "BOT_INTERVAL_SECONDS": "5",
            "BOT_DB_PATH": "/tmp/x.db",
        },
    )
    assert settings.telegram_enabled
    assert settings.interval_seconds == 5.0
    assert settings.db_path == Path("/tmp/x.db")
    assert settings.redacted()["telegram_token"] == "***"
