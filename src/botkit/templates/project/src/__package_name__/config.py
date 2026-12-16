"""Application settings, loaded from environment variables (prefix ``BOT_``).

Add a field here, document it in ``.env.example`` and both READMEs.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from botkit.config import EnvSettings, load_dotenv

ENV_PREFIX = "BOT_"


@dataclass(frozen=True)
class Settings(EnvSettings):
    # Telegram (leave empty to only log)
    telegram_token: str = ""
    telegram_chat_id: str = ""
    # Use https://tapi.bale.ai for Bale messenger
    telegram_api_base: str = "https://api.telegram.org"

    # Main loop
    interval_seconds: float = 60.0
    timezone: str = "Asia/Tehran"

    # Storage
    db_path: Path = Path("data/bot.db")
    heartbeat_path: Path = Path("data/heartbeat")

    # Networking
    http_proxy: str | None = None

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_token and self.telegram_chat_id)


def load_settings(env_file: str = ".env") -> Settings:
    load_dotenv(env_file)
    return Settings.from_env(prefix=ENV_PREFIX)
