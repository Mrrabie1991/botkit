"""Entry point: ``python -m __package_name__`` or ``__project_name__``."""

from __future__ import annotations

import argparse
import logging

from botkit.logs import setup_logging
from botkit.scheduler import Scheduler

from . import DESCRIPTION
from .bot import Bot
from .config import load_settings

log = logging.getLogger("__package_name__")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="__project_name__", description=DESCRIPTION)
    parser.add_argument("--once", action="store_true", help="run a single cycle and exit")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args(argv)

    settings = load_settings(args.env_file)
    setup_logging()
    log.info("starting", extra={"settings": settings.redacted()})

    bot = Bot(settings)
    try:
        if args.once:
            bot.tick()
            return 0
        scheduler = Scheduler(tz=settings.timezone)
        scheduler.every(settings.interval_seconds, bot.tick, name="tick")
        scheduler.run()
    finally:
        bot.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
