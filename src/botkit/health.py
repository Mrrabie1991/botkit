"""File-based heartbeat for Docker/Kubernetes health checks.

The bot calls :meth:`Heartbeat.beat` from its main loop; the container's
``HEALTHCHECK`` runs ``botkit healthcheck --file data/heartbeat --max-age 300``
which fails if the bot stopped beating (hung loop, dead thread, ...).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

__all__ = ["Heartbeat", "check_heartbeat"]


class Heartbeat:
    def __init__(self, path: str | os.PathLike[str] = "data/heartbeat") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def beat(self, **status: Any) -> None:
        """Write the current time plus optional status fields (atomically)."""
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"ts": time.time(), **status}, default=str), encoding="utf-8")
        tmp.replace(self.path)


def check_heartbeat(path: str | os.PathLike[str], max_age: float) -> tuple[bool, str]:
    """Return ``(healthy, reason)``."""
    file = Path(path)
    if not file.exists():
        return False, f"{file} does not exist"
    try:
        ts = float(json.loads(file.read_text(encoding="utf-8"))["ts"])
    except (ValueError, KeyError, TypeError) as exc:
        return False, f"unreadable heartbeat: {exc}"
    age = time.time() - ts
    if age > max_age:
        return False, f"last heartbeat {age:.0f}s ago (max {max_age:.0f}s)"
    return True, f"ok ({age:.0f}s ago)"
