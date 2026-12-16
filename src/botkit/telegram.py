"""Send notifications to Telegram (or Telegram-compatible APIs such as Bale).

This is a *notifier*, not a full bot framework: it covers the 90% case of
"push a message / file / alert to a chat" with correct handling of
Telegram's limits (4096-char messages, 429 flood control).

Example::

    from botkit.telegram import TelegramNotifier, html_escape

    tg = TelegramNotifier(token="123:ABC", chat_id="-100123456")
    tg.send(f"<b>Signal</b> BUY {html_escape(symbol)} @ {price}")

    # Bale messenger (Iranian, Bot API compatible):
    bale = TelegramNotifier(token="...", chat_id="...", api_base="https://tapi.bale.ai")

    # Forward ERROR logs to a chat:
    logging.getLogger().addHandler(TelegramLogHandler(tg))
"""

from __future__ import annotations

import asyncio
import html
import logging
import re
import time
from pathlib import Path
from typing import Any

import httpx

__all__ = [
    "BALE_API_BASE",
    "MAX_MESSAGE_LENGTH",
    "AsyncTelegramNotifier",
    "TelegramError",
    "TelegramLogHandler",
    "TelegramNotifier",
    "html_escape",
    "markdown_escape",
    "split_message",
]

log = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"
BALE_API_BASE = "https://tapi.bale.ai"
MAX_MESSAGE_LENGTH = 4096
_MD_V2_SPECIAL = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


class TelegramError(RuntimeError):
    def __init__(self, description: str, error_code: int | None = None) -> None:
        super().__init__(f"Telegram API error {error_code}: {description}")
        self.description = description
        self.error_code = error_code


def html_escape(text: object) -> str:
    """Escape text for ``parse_mode=HTML``."""
    return html.escape(str(text), quote=False)


def markdown_escape(text: object) -> str:
    """Escape text for ``parse_mode=MarkdownV2``."""
    return _MD_V2_SPECIAL.sub(r"\\\1", str(text))


def split_message(text: str, limit: int = MAX_MESSAGE_LENGTH) -> list[str]:
    """Split ``text`` into chunks <= ``limit``, preferring newline/space boundaries."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    rest = text
    while len(rest) > limit:
        cut = rest.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = rest.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip("\n ")
    if rest:
        chunks.append(rest)
    return chunks


class _Base:
    def __init__(
        self,
        token: str,
        chat_id: int | str | None = None,
        *,
        parse_mode: str | None = "HTML",
        api_base: str = TELEGRAM_API_BASE,
        disable_preview: bool = True,
        timeout: float = 20.0,
        max_retries: int = 3,
        proxy: str | None = None,
    ) -> None:
        if not token:
            raise ValueError("Telegram token is empty")
        self.chat_id = chat_id
        self.parse_mode = parse_mode
        self.disable_preview = disable_preview
        self.max_retries = max_retries
        self._url = f"{api_base.rstrip('/')}/bot{token}/"
        self._client_kwargs: dict[str, Any] = {"timeout": timeout}
        if proxy:
            self._client_kwargs["proxy"] = proxy

    def _chat(self, chat_id: int | str | None) -> int | str:
        target = chat_id if chat_id is not None else self.chat_id
        if target is None:
            raise ValueError("chat_id is required (pass it here or to the constructor)")
        return target

    def _message_payloads(
        self, text: str, chat_id: int | str | None, extra: dict[str, Any]
    ) -> list[dict[str, Any]]:
        base: dict[str, Any] = {"chat_id": self._chat(chat_id)}
        if self.parse_mode:
            base["parse_mode"] = self.parse_mode
        if self.disable_preview:
            base["link_preview_options"] = {"is_disabled": True}
        base.update(extra)
        return [{**base, "text": chunk} for chunk in split_message(text)]

    @staticmethod
    def _parse(response: httpx.Response) -> tuple[Any, float | None]:
        """Return ``(result, retry_after)``; raise on non-retryable errors."""
        try:
            data = response.json()
        except ValueError:
            if response.status_code >= 500:
                return None, 1.0
            raise TelegramError(response.text[:200], response.status_code) from None
        if data.get("ok"):
            return data.get("result"), None
        code = data.get("error_code", response.status_code)
        if code == 429:
            return None, float(data.get("parameters", {}).get("retry_after", 1))
        if isinstance(code, int) and code >= 500:
            return None, 1.0
        raise TelegramError(data.get("description", "unknown error"), code)


class TelegramNotifier(_Base):
    """Synchronous notifier (safe to use from threads and scripts)."""

    def __init__(self, token: str, chat_id: int | str | None = None, **kwargs: Any) -> None:
        super().__init__(token, chat_id, **kwargs)
        self._client = httpx.Client(**self._client_kwargs)

    def call(self, method: str, *, files: dict[str, Any] | None = None, **params: Any) -> Any:
        """Call any Bot API method, e.g. ``call("getMe")``."""
        for attempt in range(1, self.max_retries + 1):
            try:
                if files:
                    response = self._client.post(self._url + method, data=params, files=files)
                else:
                    response = self._client.post(self._url + method, json=params)
            except httpx.TransportError:
                if attempt == self.max_retries:
                    raise
                time.sleep(attempt)
                continue
            result, wait = self._parse(response)
            if wait is None:
                return result
            if attempt == self.max_retries:
                raise TelegramError("rate limited / server error, gave up", response.status_code)
            log.warning("telegram %s throttled, sleeping %.1fs", method, wait)
            time.sleep(wait)
        raise AssertionError("unreachable")

    def send(self, text: str, chat_id: int | str | None = None, **extra: Any) -> list[Any]:
        """Send a (possibly long) text message. Returns the sent Message objects."""
        return [self.call("sendMessage", **p) for p in self._message_payloads(text, chat_id, extra)]

    def send_document(
        self,
        path: str | Path,
        caption: str = "",
        chat_id: int | str | None = None,
    ) -> Any:
        file = Path(path)
        params: dict[str, Any] = {"chat_id": self._chat(chat_id), "caption": caption[:1024]}
        if self.parse_mode:
            params["parse_mode"] = self.parse_mode
        with file.open("rb") as fh:
            return self.call("sendDocument", files={"document": (file.name, fh)}, **params)

    def send_photo(
        self, photo: str | Path | bytes, caption: str = "", chat_id: int | str | None = None
    ) -> Any:
        params: dict[str, Any] = {"chat_id": self._chat(chat_id), "caption": caption[:1024]}
        if self.parse_mode:
            params["parse_mode"] = self.parse_mode
        if isinstance(photo, bytes):
            return self.call("sendPhoto", files={"photo": ("photo.png", photo)}, **params)
        if isinstance(photo, str) and photo.startswith(("http://", "https://")):
            return self.call("sendPhoto", photo=photo, **params)
        file = Path(photo)
        with file.open("rb") as fh:
            return self.call("sendPhoto", files={"photo": (file.name, fh)}, **params)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> TelegramNotifier:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


class AsyncTelegramNotifier(_Base):
    """``asyncio`` notifier with the same API as :class:`TelegramNotifier`."""

    def __init__(self, token: str, chat_id: int | str | None = None, **kwargs: Any) -> None:
        super().__init__(token, chat_id, **kwargs)
        self._client = httpx.AsyncClient(**self._client_kwargs)

    async def call(self, method: str, *, files: dict[str, Any] | None = None, **params: Any) -> Any:
        for attempt in range(1, self.max_retries + 1):
            try:
                if files:
                    response = await self._client.post(self._url + method, data=params, files=files)
                else:
                    response = await self._client.post(self._url + method, json=params)
            except httpx.TransportError:
                if attempt == self.max_retries:
                    raise
                await asyncio.sleep(attempt)
                continue
            result, wait = self._parse(response)
            if wait is None:
                return result
            if attempt == self.max_retries:
                raise TelegramError("rate limited / server error, gave up", response.status_code)
            log.warning("telegram %s throttled, sleeping %.1fs", method, wait)
            await asyncio.sleep(wait)
        raise AssertionError("unreachable")

    async def send(self, text: str, chat_id: int | str | None = None, **extra: Any) -> list[Any]:
        return [
            await self.call("sendMessage", **p)
            for p in self._message_payloads(text, chat_id, extra)
        ]

    async def send_document(
        self, path: str | Path, caption: str = "", chat_id: int | str | None = None
    ) -> Any:
        file = Path(path)
        params: dict[str, Any] = {"chat_id": self._chat(chat_id), "caption": caption[:1024]}
        if self.parse_mode:
            params["parse_mode"] = self.parse_mode
        return await self.call(
            "sendDocument", files={"document": (file.name, file.read_bytes())}, **params
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncTelegramNotifier:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()


class TelegramLogHandler(logging.Handler):
    """Logging handler that forwards records (default: ERROR+) to Telegram.

    Failures to send are swallowed so logging can never crash the bot.
    """

    def __init__(
        self,
        notifier: TelegramNotifier,
        level: int = logging.ERROR,
        prefix: str = "",
    ) -> None:
        super().__init__(level)
        self.notifier = notifier
        self.prefix = prefix

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record)
            body = (
                f"{self.prefix}<b>{record.levelname}</b> <code>{html_escape(record.name)}</code>\n"
            )
            body += f"<pre>{html_escape(text[-3500:])}</pre>"
            old_mode = self.notifier.parse_mode
            self.notifier.parse_mode = "HTML"
            try:
                self.notifier.send(body)
            finally:
                self.notifier.parse_mode = old_mode
        except Exception:
            self.handleError(record)
