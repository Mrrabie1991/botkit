import asyncio
import json
import logging
from pathlib import Path

import httpx
import pytest

from botkit.telegram import (
    AsyncTelegramNotifier,
    TelegramError,
    TelegramLogHandler,
    TelegramNotifier,
    html_escape,
    markdown_escape,
    split_message,
)


def fake_api(responses: list[httpx.Response] | None = None):
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if responses:
            return responses.pop(0)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(calls)}})

    return httpx.MockTransport(handler), calls


def notifier(transport: httpx.MockTransport, **kw) -> TelegramNotifier:
    tg = TelegramNotifier("123:abc", chat_id=42, **kw)
    tg._client = httpx.Client(transport=transport)
    return tg


def test_escaping() -> None:
    assert html_escape("<b>&") == "&lt;b&gt;&amp;"
    assert markdown_escape("1.5*2") == "1\\.5\\*2"


def test_split_message_prefers_newlines() -> None:
    text = ("a" * 60 + "\n") * 10
    chunks = split_message(text, limit=150)
    assert all(len(c) <= 150 for c in chunks)
    assert "".join(chunks).replace("\n", "") == text.replace("\n", "")
    assert split_message("short") == ["short"]
    hard = split_message("x" * 250, limit=100)
    assert [len(c) for c in hard] == [100, 100, 50]


def test_send_long_message_is_chunked() -> None:
    transport, calls = fake_api()
    tg = notifier(transport)
    results = tg.send("word " * 2000)
    assert len(results) == len(calls) > 1
    body = json.loads(calls[0].content)
    assert body["chat_id"] == 42
    assert body["parse_mode"] == "HTML"
    assert calls[0].url.path == "/bot123:abc/sendMessage"


def test_flood_control_waits_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("botkit.telegram.time.sleep", slept.append)
    transport, calls = fake_api(
        [
            httpx.Response(
                429,
                json={"ok": False, "error_code": 429, "parameters": {"retry_after": 3}},
            )
        ]
    )
    notifier(transport).send("hi")
    assert slept == [3.0]
    assert len(calls) == 2


def test_api_error_raises() -> None:
    transport, _ = fake_api(
        [
            httpx.Response(
                400, json={"ok": False, "error_code": 400, "description": "chat not found"}
            )
        ]
    )
    with pytest.raises(TelegramError, match="chat not found"):
        notifier(transport).send("hi")


def test_bale_api_base_and_document(tmp_path: Path) -> None:
    transport, calls = fake_api()
    tg = TelegramNotifier("t0k", chat_id="1", api_base="https://tapi.bale.ai")
    tg._client = httpx.Client(transport=transport)
    file = tmp_path / "report.csv"
    file.write_text("a,b\n1,2\n")
    tg.send_document(file, caption="report")
    assert str(calls[0].url).startswith("https://tapi.bale.ai/bott0k/sendDocument")
    assert b"report.csv" in calls[0].content


def test_chat_id_required() -> None:
    tg = TelegramNotifier("x")
    with pytest.raises(ValueError):
        tg.send("hi")


def test_log_handler_sends_errors() -> None:
    transport, calls = fake_api()
    handler = TelegramLogHandler(notifier(transport, parse_mode=None), prefix="[bot] ")
    logger = logging.getLogger("tg-test")
    logger.addHandler(handler)
    logger.propagate = False
    logger.info("ignored")
    logger.error("db <down>")
    assert len(calls) == 1
    body = json.loads(calls[0].content)
    assert "db &lt;down&gt;" in body["text"]
    assert body["parse_mode"] == "HTML"
    assert handler.notifier.parse_mode is None


def test_async_notifier() -> None:
    transport, calls = fake_api()

    async def run() -> None:
        tg = AsyncTelegramNotifier("1:a", chat_id=5)
        tg._client = httpx.AsyncClient(transport=transport)
        async with tg:
            await tg.send("hello")

    asyncio.run(run())
    assert json.loads(calls[0].content)["text"] == "hello"


def test_notifier_protocol_and_multi() -> None:
    from botkit.notify import MemoryNotifier, MultiNotifier, Notifier, NullNotifier

    class Broken:
        def send(self, text: str) -> None:
            raise RuntimeError("down")

    memory = MemoryNotifier()
    multi = MultiNotifier(Broken(), NullNotifier(), memory)
    multi.send("hi")
    assert memory.messages == ["hi"]
    assert isinstance(TelegramNotifier("1:a", chat_id=1), Notifier)
