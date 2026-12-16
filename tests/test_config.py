from dataclasses import dataclass, field
from pathlib import Path

import pytest

from botkit.config import (
    ConfigError,
    EnvSettings,
    env_bool,
    env_int,
    env_list,
    load_dotenv,
    parse_dotenv,
)


def test_parse_dotenv_handles_quotes_comments_and_export() -> None:
    text = """
    # comment
    export TOKEN="abc def"
    SINGLE='x # not a comment'
    PLAIN=value # trailing comment
    MULTI="line1\\nline2"
    EMPTY=
    """
    assert parse_dotenv(text) == {
        "TOKEN": "abc def",
        "SINGLE": "x # not a comment",
        "PLAIN": "value",
        "MULTI": "line1\nline2",
        "EMPTY": "",
    }


def test_load_dotenv_does_not_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env = tmp_path / ".env"
    env.write_text("BK_A=from_file\nBK_B=from_file\n")
    monkeypatch.setenv("BK_A", "real")
    monkeypatch.delenv("BK_B", raising=False)
    load_dotenv(env)
    import os

    assert os.environ["BK_A"] == "real"
    assert os.environ["BK_B"] == "from_file"
    monkeypatch.delenv("BK_B")


def test_missing_dotenv_is_fine(tmp_path: Path) -> None:
    assert load_dotenv(tmp_path / "nope") == {}


def test_scalar_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BK_N", "42")
    monkeypatch.setenv("BK_FLAG", "yes")
    monkeypatch.setenv("BK_LIST", "a, b ,,c")
    assert env_int("BK_N") == 42
    assert env_bool("BK_FLAG") is True
    assert env_list("BK_LIST") == ["a", "b", "c"]
    assert env_int("BK_MISSING", 7) == 7
    with pytest.raises(ConfigError):
        env_int("BK_MISSING")


@dataclass(frozen=True)
class Sample(EnvSettings):
    token: str
    chat_id: int
    ratio: float = 0.5
    debug: bool = False
    symbols: list[str] = field(default_factory=lambda: ["BTC"])
    ids: tuple[int, ...] = ()
    proxy: str | None = None
    path: Path = Path("data")
    extra: dict = field(default_factory=dict)


def test_env_settings_typed_parsing() -> None:
    s = Sample.from_env(
        prefix="APP_",
        environ={
            "APP_TOKEN": "secret",
            "APP_CHAT_ID": "-100",
            "APP_DEBUG": "true",
            "APP_SYMBOLS": "ETH,SOL",
            "APP_IDS": "[1, 2, 3]",
            "APP_PROXY": "",
            "APP_PATH": "/tmp/x",
            "APP_EXTRA": '{"a": 1}',
        },
    )
    assert s.chat_id == -100
    assert s.debug is True
    assert s.symbols == ["ETH", "SOL"]
    assert s.ids == (1, 2, 3)
    assert s.proxy is None
    assert s.path == Path("/tmp/x")
    assert s.extra == {"a": 1}
    assert s.ratio == 0.5
    assert s.redacted()["token"] == "***"


def test_env_settings_reports_all_missing() -> None:
    with pytest.raises(ConfigError, match="APP_TOKEN, APP_CHAT_ID"):
        Sample.from_env(prefix="APP_", environ={})


def test_env_settings_bad_value() -> None:
    with pytest.raises(ConfigError, match="APP_CHAT_ID"):
        Sample.from_env(prefix="APP_", environ={"APP_TOKEN": "x", "APP_CHAT_ID": "abc"})
