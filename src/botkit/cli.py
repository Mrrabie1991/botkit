"""``botkit`` command line.

Commands::

    botkit new my-bot --description "Watches X and alerts on Telegram"
    botkit new my-bot --vendor          # copy botkit into the project (no external dep)
    botkit healthcheck --file data/heartbeat --max-age 300
    botkit jalali 2024-03-20            # 1403/01/01
    botkit jalali 1403/01/01            # 2024-03-20
"""

from __future__ import annotations

import argparse
import keyword
import os
import re
import shutil
import subprocess
import sys
import textwrap
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any

from . import __version__

DEFAULT_GITHUB_USER = os.environ.get("BOTKIT_GITHUB_USER", "Mrrabie1991")
DEFAULT_AUTHOR = os.environ.get("BOTKIT_AUTHOR", "Mohammad Reza")
TEXT_SUFFIXES = {".py", ".md", ".toml", ".yml", ".yaml", ".txt", ".cfg", ".ini", ".example", ""}


def _package_name(project: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", project).strip("_").lower()
    if not name or name[0].isdigit() or keyword.iskeyword(name):
        name = f"bot_{name}"
    return name


def _target_name(part: str, package: str) -> str:
    if part.startswith("dot-"):
        part = "." + part[4:]
    return part.replace("__package_name__", package)


def _render(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace(f"__{key}__", value)
    return text


def scaffold(
    project: str,
    *,
    dest: Path,
    description: str,
    author: str,
    github_user: str,
    vendor: bool = False,
    botkit_source: str | None = None,
    force: bool = False,
) -> Path:
    """Generate a new bot project from the built-in template. Returns its path."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", project):
        raise ValueError("project name must start with a letter: letters, digits, - and _")
    package = _package_name(project)
    root = dest / project
    if root.exists() and any(root.iterdir()) and not force:
        raise FileExistsError(f"{root} exists and is not empty (use --force)")

    if vendor:
        dependency = '"httpx>=0.27",\n    "tzdata>=2024.1",'
        wheel_packages = f'"src/{package}", "src/botkit"'
    else:
        source = botkit_source or f"git+https://github.com/{github_user}/botkit.git@v{__version__}"
        dependency = f'"botkit @ {source}",'
        wheel_packages = f'"src/{package}"'

    description = " ".join(description.replace('"', "'").replace("\\", "/").split())
    doc = textwrap.fill(description, width=88, subsequent_indent="") or project
    values = {
        "description_doc": doc,
        "project_name": project,
        "package_name": package,
        "description": description,
        "author": author,
        "github_user": github_user,
        "year": str(date.today().year),
        "botkit_dependency": dependency,
        "wheel_packages": wheel_packages,
        "docker_git": "" if vendor else _DOCKER_GIT,
    }

    template_root = resources.files("botkit") / "templates" / "project"
    if not template_root.is_dir():
        raise RuntimeError("templates not available (vendored copy?); use the installed botkit")

    def copy_tree(src: Any, out: Path) -> None:  # importlib Traversable
        out.mkdir(parents=True, exist_ok=True)
        for entry in src.iterdir():
            if entry.name in {"__pycache__"} or entry.name.endswith(".pyc"):
                continue
            target = out / _target_name(entry.name, package)
            if entry.is_dir():
                copy_tree(entry, target)
                continue
            data = entry.read_bytes()
            if Path(entry.name).suffix in TEXT_SUFFIXES or entry.name == "Makefile":
                data = _render(data.decode("utf-8"), values).encode("utf-8")
            target.write_bytes(data)

    copy_tree(template_root, root)

    if vendor:
        src_pkg = Path(str(resources.files("botkit")))
        shutil.copytree(
            src_pkg,
            root / "src" / "botkit",
            ignore=shutil.ignore_patterns("templates", "__pycache__", "*.pyc", "cli.py"),
            dirs_exist_ok=True,
        )
        (root / "src" / "botkit" / "__main__.py").write_text(_VENDORED_MAIN, encoding="utf-8")
    return root


_DOCKER_GIT = """# git is needed to install botkit from its git URL
RUN apt-get update && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

"""

# A vendored copy has no scaffold command, only the runtime helpers.
_VENDORED_MAIN = '''"""Vendored botkit: ``python -m botkit healthcheck --file F --max-age S``."""

import argparse
import sys

from .health import check_heartbeat

parser = argparse.ArgumentParser(prog="botkit")
sub = parser.add_subparsers(dest="cmd", required=True)
hc = sub.add_parser("healthcheck")
hc.add_argument("--file", default="data/heartbeat")
hc.add_argument("--max-age", type=float, default=300)
args = parser.parse_args()
ok, reason = check_heartbeat(args.file, args.max_age)
print(reason)
sys.exit(0 if ok else 1)
'''


def _cmd_new(args: argparse.Namespace) -> int:
    root = scaffold(
        args.name,
        dest=Path(args.dir),
        description=args.description,
        author=args.author,
        github_user=args.github_user,
        vendor=args.vendor,
        botkit_source=args.botkit_source,
        force=args.force,
    )
    if args.git:
        try:
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"warning: git init failed: {exc}", file=sys.stderr)
    print(f"Created {root}\n")
    print("Next steps:")
    print(f"  cd {root}")
    print("  cp .env.example .env")
    print('  python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"')
    print("  pytest")
    return 0


def _cmd_healthcheck(args: argparse.Namespace) -> int:
    from .health import check_heartbeat

    ok, reason = check_heartbeat(args.file, args.max_age)
    print(reason)
    return 0 if ok else 1


def _cmd_jalali(args: argparse.Namespace) -> int:
    from .jalali import JalaliDate
    from .persian import to_english_digits

    text = to_english_digits(args.date).strip() if args.date else ""
    if not text:
        today = JalaliDate.today()
        print(f"{today}  {today.strftime('%A %-d %B %Y')}  ({today.to_gregorian()})")
        return 0
    year = int(re.split(r"[/\-.]", text)[0])
    if year < 1700:
        jd = JalaliDate.parse(text)
        print(jd.to_gregorian().isoformat())
    else:
        print(JalaliDate.from_gregorian(date.fromisoformat(text.replace("/", "-"))))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="botkit", description="Toolkit for Python bots.")
    parser.add_argument("--version", action="version", version=f"botkit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    new = sub.add_parser("new", help="create a new bot project")
    new.add_argument("name", help="project name, e.g. price-alert-bot")
    new.add_argument("--description", "-d", default="A production-ready Python bot.")
    new.add_argument("--author", default=DEFAULT_AUTHOR)
    new.add_argument("--github-user", default=DEFAULT_GITHUB_USER)
    new.add_argument("--dir", default=".", help="parent directory (default: current)")
    new.add_argument("--vendor", action="store_true", help="copy botkit into the project")
    new.add_argument("--botkit-source", help="pip requirement source for botkit")
    new.add_argument("--no-git", dest="git", action="store_false", help="skip git init")
    new.add_argument("--force", action="store_true", help="write into a non-empty directory")
    new.set_defaults(func=_cmd_new)

    hc = sub.add_parser("healthcheck", help="exit 1 if the heartbeat file is stale")
    hc.add_argument("--file", default="data/heartbeat")
    hc.add_argument("--max-age", type=float, default=300.0, help="seconds")
    hc.set_defaults(func=_cmd_healthcheck)

    jl = sub.add_parser("jalali", help="convert dates between Jalali and Gregorian")
    jl.add_argument("date", nargs="?", help="1403/01/01 or 2024-03-20 (default: today)")
    jl.set_defaults(func=_cmd_jalali)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileExistsError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
