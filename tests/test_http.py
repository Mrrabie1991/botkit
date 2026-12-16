import asyncio

import httpx
import pytest

from botkit.http import AsyncHttpClient, HttpClient


def make_handler(responses: list):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        item = responses[min(len(calls) - 1, len(responses) - 1)]
        if isinstance(item, Exception):
            raise item
        return item

    return handler, calls


def test_retries_on_5xx_then_succeeds() -> None:
    handler, calls = make_handler([httpx.Response(503), httpx.Response(200, json={"ok": True})])
    with HttpClient(transport=httpx.MockTransport(handler), backoff=0) as http:
        assert http.get_json("https://x.test/a") == {"ok": True}
    assert len(calls) == 2
    assert "Mozilla" in calls[0].headers["user-agent"]


def test_retry_after_header_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("botkit.http.time.sleep", slept.append)
    handler, _ = make_handler(
        [httpx.Response(429, headers={"Retry-After": "2"}), httpx.Response(200, text="ok")]
    )
    with HttpClient(transport=httpx.MockTransport(handler)) as http:
        assert http.get("https://x.test/").text == "ok"
    assert slept == [2.0]


def test_network_errors_retry_then_raise() -> None:
    handler, calls = make_handler([httpx.ConnectError("down")])
    http = HttpClient(transport=httpx.MockTransport(handler), retries=3, backoff=0)
    with http, pytest.raises(httpx.ConnectError):
        http.get("https://x.test/")
    assert len(calls) == 3


def test_4xx_not_retried_and_raises() -> None:
    handler, calls = make_handler([httpx.Response(404)])
    http = HttpClient(transport=httpx.MockTransport(handler), backoff=0)
    with http, pytest.raises(httpx.HTTPStatusError):
        http.get("https://x.test/")
    assert len(calls) == 1


def test_raise_for_status_disabled_returns_last_response() -> None:
    handler, calls = make_handler([httpx.Response(500)])
    client = HttpClient(
        transport=httpx.MockTransport(handler), backoff=0, retries=2, raise_for_status=False
    )
    assert client.get("https://x.test/").status_code == 500
    assert len(calls) == 2
    client.close()


def test_async_client() -> None:
    handler, calls = make_handler([httpx.Response(502), httpx.Response(200, json=[1])])

    async def run() -> object:
        async with AsyncHttpClient(transport=httpx.MockTransport(handler), backoff=0) as http:
            return await http.post_json("https://x.test/", {"a": 1})

    assert asyncio.run(run()) == [1]
    assert calls[-1].method == "POST"
