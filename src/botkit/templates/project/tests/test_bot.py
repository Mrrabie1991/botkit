from pathlib import Path

from botkit.notify import MemoryNotifier

from __package_name__.bot import Bot
from __package_name__.config import Settings


def make_bot(tmp_path: Path, items: list[dict]) -> tuple[Bot, MemoryNotifier]:
    settings = Settings(db_path=tmp_path / "bot.db", heartbeat_path=tmp_path / "hb")
    notifier = MemoryNotifier()
    bot = Bot(settings, notifier=notifier)
    bot.fetch = lambda: items  # type: ignore[method-assign]
    return bot, notifier


def test_tick_notifies_only_new_items(tmp_path: Path) -> None:
    bot, notifier = make_bot(tmp_path, [{"id": "1", "title": "a"}, {"id": "2", "title": "b"}])
    assert bot.tick() == 2
    assert bot.tick() == 0
    assert len(notifier.messages) == 2
    assert "<b>New item</b>" in notifier.messages[0]
    assert (tmp_path / "hb").exists()
    bot.close()
