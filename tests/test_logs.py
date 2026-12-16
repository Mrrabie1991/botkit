import json
import logging
from pathlib import Path

import pytest

from botkit.logs import JsonFormatter, redact, setup_logging


def test_redact_telegram_token_and_params() -> None:
    token = "123456789:" + "A" * 35
    text = f"POST https://api.telegram.org/bot{token}/sendMessage?api_key=xyz"
    out = redact(text)
    assert token not in out
    assert "api_key=***" in out
    assert redact("Authorization: Bearer abc.def") == "Authorization: Bearer ***"


def test_json_formatter_includes_extras() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    record.symbol = "BTC"
    data = json.loads(JsonFormatter().format(record))
    assert data["msg"] == "hello world"
    assert data["symbol"] == "BTC"
    assert data["level"] == "INFO"


def test_setup_logging_writes_redacted_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_file = tmp_path / "logs" / "bot.log"
    setup_logging("DEBUG", log_file=log_file)
    token = "987654321:" + "b" * 35
    logging.getLogger("t").info("token is %s", token, extra={"k": 1})
    for h in logging.getLogger().handlers:
        h.flush()
    content = log_file.read_text()
    assert token not in content
    assert '"k": 1' in content
    assert token not in capsys.readouterr().err
    setup_logging("WARNING")
