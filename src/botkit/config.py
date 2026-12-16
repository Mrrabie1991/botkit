"""Environment-based configuration.

Twelve-factor style: every setting comes from environment variables, with an
optional ``.env`` file for local development. For larger configs, keep a
YAML/TOML/JSON file in git with ``${SECRET}`` placeholders and load it with
:func:`load_config_file`. No third-party dependency (YAML is optional).

Example::

    from dataclasses import dataclass, field
    from botkit.config import EnvSettings, load_dotenv

    @dataclass(frozen=True)
    class Settings(EnvSettings):
        telegram_token: str
        chat_id: int
        poll_seconds: float = 60.0
        symbols: list[str] = field(default_factory=lambda: ["BTCUSDT"])
        dry_run: bool = True

    load_dotenv()                       # optional, never overrides real env vars
    settings = Settings.from_env(prefix="BOT_")   # reads BOT_TELEGRAM_TOKEN, ...
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import sys
import types
import typing
from collections.abc import Mapping
from pathlib import Path
from typing import Any, TypeVar, Union, get_args, get_origin

__all__ = [
    "ConfigError",
    "EnvSettings",
    "env_bool",
    "env_float",
    "env_int",
    "env_list",
    "env_str",
    "expand_env",
    "load_config_file",
    "load_dotenv",
    "parse_bool",
    "parse_dotenv",
]

T = TypeVar("T", bound="EnvSettings")

_TRUE = {"1", "true", "yes", "y", "on"}
_FALSE = {"0", "false", "no", "n", "off", ""}
_LINE_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_.]*)\s*=\s*(.*)?\s*$")


class ConfigError(ValueError):
    """Raised when a required setting is missing or cannot be parsed."""


# --------------------------------------------------------------------------- #
# .env parsing
# --------------------------------------------------------------------------- #
def parse_dotenv(text: str) -> dict[str, str]:
    """Parse the contents of a ``.env`` file into a dict.

    Supports comments, ``export`` prefixes, single/double quotes, inline
    comments after unquoted values and ``\\n`` escapes inside double quotes.
    """
    result: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _LINE_RE.match(line)
        if not match:
            continue
        key, value = match.group(1), (match.group(2) or "").strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            quote, value = value[0], value[1:-1]
            if quote == '"':
                value = value.replace("\\n", "\n").replace('\\"', '"')
        else:
            value = value.split(" #", 1)[0].strip()
        result[key] = value
    return result


def load_dotenv(path: str | os.PathLike[str] = ".env", *, override: bool = False) -> dict[str, str]:
    """Load ``path`` into ``os.environ``. Missing file is not an error.

    Real environment variables win unless ``override=True``, so the same code
    works locally (``.env``) and in Docker/CI (real env vars).
    Returns the parsed key/values.
    """
    file = Path(path)
    if not file.is_file():
        return {}
    values = parse_dotenv(file.read_text(encoding="utf-8"))
    for key, value in values.items():
        if override or key not in os.environ:
            os.environ[key] = value
    return values


# --------------------------------------------------------------------------- #
# Config files with ${VAR} placeholders
# --------------------------------------------------------------------------- #
_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-(.*?))?\}")


def expand_env(
    value: Any, environ: Mapping[str, str] | None = None, *, strict: bool = False
) -> Any:
    """Recursively replace ``${VAR}`` and ``${VAR:-default}`` inside strings.

    Works on nested dicts/lists, so a whole YAML/TOML/JSON config can be
    expanded at once. Secrets stay in the environment, the file stays in git.
    Unknown variables become ``""`` (or raise :class:`ConfigError` if ``strict``).
    """
    env = os.environ if environ is None else environ
    if isinstance(value, str):

        def repl(match: re.Match[str]) -> str:
            name, default = match.group(1), match.group(2)
            if name in env:
                return env[name]
            if default is not None:
                return default
            if strict:
                raise ConfigError(f"Environment variable {name} is not set")
            return ""

        return _PLACEHOLDER.sub(repl, value)
    if isinstance(value, dict):
        return {k: expand_env(v, env, strict=strict) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_env(v, env, strict=strict) for v in value]
    return value


def load_config_file(
    path: str | os.PathLike[str],
    *,
    dotenv: str | os.PathLike[str] | None = ".env",
    expand: bool = True,
    strict: bool = False,
) -> dict[str, Any]:
    """Load a ``.toml``, ``.json``, ``.yaml`` or ``.yml`` file into a dict.

    Loads ``dotenv`` first (if it exists), then expands ``${VAR}`` placeholders.
    YAML needs PyYAML (``pip install "botkit[yaml]"``); TOML needs Python 3.11+.
    Validate the result with your own dataclass or pydantic model.
    """
    file = Path(path)
    if not file.is_file():
        raise ConfigError(f"Config file not found: {file}")
    if dotenv is not None:
        load_dotenv(dotenv)
    text = file.read_text(encoding="utf-8")
    suffix = file.suffix.lower()
    data: Any
    if suffix == ".json":
        data = json.loads(text)
    elif suffix == ".toml":
        if sys.version_info >= (3, 11):
            import tomllib

            data = tomllib.loads(text)
        else:  # pragma: no cover
            raise ConfigError("TOML config needs Python 3.11+")
    elif suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore[import-untyped, unused-ignore]
        except ModuleNotFoundError as exc:
            raise ConfigError('YAML config needs PyYAML: pip install "botkit[yaml]"') from exc
        data = yaml.safe_load(text) or {}
    else:
        raise ConfigError(f"Unsupported config format: {suffix}")
    if not isinstance(data, dict):
        raise ConfigError(f"{file}: top level must be a mapping")
    return typing.cast(dict[str, Any], expand_env(data, strict=strict) if expand else data)


# --------------------------------------------------------------------------- #
# Scalar helpers
# --------------------------------------------------------------------------- #
def parse_bool(value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in _TRUE:
        return True
    if lowered in _FALSE:
        return False
    raise ConfigError(f"Cannot parse boolean from {value!r}")


_MISSING: Any = object()


def _get(name: str, default: Any) -> str | Any:
    value = os.environ.get(name)
    if value is None:
        if default is _MISSING:
            raise ConfigError(f"Missing required environment variable {name}")
        return default
    return value


def env_str(name: str, default: Any = _MISSING) -> str:
    return typing.cast(str, _get(name, default))


def env_int(name: str, default: Any = _MISSING) -> int:
    value = _get(name, default)
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} must be an integer, got {value!r}") from exc


def env_float(name: str, default: Any = _MISSING) -> float:
    value = _get(name, default)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"{name} must be a number, got {value!r}") from exc


def env_bool(name: str, default: Any = _MISSING) -> bool:
    value = _get(name, default)
    return value if isinstance(value, bool) else parse_bool(value)


def env_list(name: str, default: Any = _MISSING, *, sep: str = ",") -> list[str]:
    value = _get(name, default)
    if isinstance(value, list):
        return value
    return [item.strip() for item in str(value).split(sep) if item.strip()]


# --------------------------------------------------------------------------- #
# Typed settings dataclass
# --------------------------------------------------------------------------- #
def _coerce(raw: str, tp: Any, name: str) -> Any:
    origin = get_origin(tp)
    # Optional[X] / X | None
    if origin in (Union, types.UnionType):
        args = [a for a in get_args(tp) if a is not type(None)]
        if raw.strip().lower() in {"", "none", "null"}:
            return None
        return _coerce(raw, args[0], name)
    try:
        if tp is bool:
            return parse_bool(raw)
        if tp in (int, float, str):
            return tp(raw)
        if tp is Path:
            return Path(raw).expanduser()
        if origin in (list, tuple, set, frozenset):
            (item_tp, *_) = get_args(tp) or (str,)
            stripped = raw.strip()
            if stripped.startswith("["):
                items = json.loads(stripped)
            else:
                items = [p.strip() for p in raw.split(",") if p.strip()]
            converted = [_coerce(str(i), item_tp, name) for i in items]
            return origin(converted)
        if origin is dict or tp is dict:
            return json.loads(raw)
    except ConfigError:
        raise
    except (ValueError, TypeError) as exc:
        raise ConfigError(f"{name}: cannot convert {raw!r} to {tp}") from exc
    raise ConfigError(f"{name}: unsupported type {tp}")


class EnvSettings:
    """Mixin for ``@dataclass`` settings classes loaded from the environment.

    Field ``api_key`` is read from ``{prefix}API_KEY``. Supported types: str,
    int, float, bool, Path, Optional[...], list/tuple/set of scalars (comma
    separated or JSON) and dict (JSON). Fields without defaults are required.
    """

    @classmethod
    def from_env(
        cls: type[T],
        prefix: str = "",
        environ: Mapping[str, str] | None = None,
    ) -> T:
        if not dataclasses.is_dataclass(cls):
            raise TypeError(f"{cls.__name__} must be decorated with @dataclass")
        env = os.environ if environ is None else environ
        hints = typing.get_type_hints(cls)
        kwargs: dict[str, Any] = {}
        missing: list[str] = []
        for field in dataclasses.fields(cls):
            if not field.init:
                continue
            var = f"{prefix}{field.name}".upper()
            if var in env:
                kwargs[field.name] = _coerce(env[var], hints[field.name], var)
            elif (
                field.default is dataclasses.MISSING
                and field.default_factory is dataclasses.MISSING
            ):
                missing.append(var)
        if missing:
            raise ConfigError("Missing required environment variables: " + ", ".join(missing))
        return cls(**kwargs)

    def redacted(self) -> dict[str, Any]:
        """Return settings as a dict with secret-looking values masked (safe to log)."""
        secret = re.compile(r"(token|secret|password|passwd|key|cookie|session)", re.I)
        data = dataclasses.asdict(typing.cast(Any, self))
        return {
            k: ("***" if secret.search(k) and v not in (None, "") else v) for k, v in data.items()
        }
