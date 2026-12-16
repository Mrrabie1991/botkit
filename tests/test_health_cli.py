import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from botkit.cli import _package_name, main, scaffold
from botkit.health import Heartbeat, check_heartbeat


def test_heartbeat(tmp_path: Path) -> None:
    path = tmp_path / "hb"
    assert not check_heartbeat(path, 10)[0]
    Heartbeat(path).beat(items=3)
    ok, reason = check_heartbeat(path, 10)
    assert ok, reason
    assert json.loads(path.read_text())["items"] == 3
    path.write_text(json.dumps({"ts": time.time() - 100}))
    assert not check_heartbeat(path, 10)[0]
    path.write_text("garbage")
    assert not check_heartbeat(path, 10)[0]


def test_cli_healthcheck_exit_codes(tmp_path: Path) -> None:
    path = tmp_path / "hb"
    assert main(["healthcheck", "--file", str(path)]) == 1
    Heartbeat(path).beat()
    assert main(["healthcheck", "--file", str(path), "--max-age", "60"]) == 0


def test_cli_jalali(capsys: pytest.CaptureFixture[str]) -> None:
    main(["jalali", "2024-03-20"])
    main(["jalali", "۱۴۰۳/۰۱/۰۱"])
    assert capsys.readouterr().out.split() == ["1403/01/01", "2024-03-20"]


def test_package_name() -> None:
    assert _package_name("Price-Alert Bot") == "price_alert_bot"
    assert _package_name("class") == "bot_class"


def _generated_files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_scaffold_layout(tmp_path: Path) -> None:
    root = scaffold(
        "price-alert-bot",
        dest=tmp_path,
        description="Alerts on prices",
        author="Tester",
        github_user="someone",
    )
    files = _generated_files(root)
    for expected in [
        "README.md",
        "README.fa.md",
        "CLAUDE.md",
        "LICENSE",
        "Makefile",
        "Dockerfile",
        "docker-compose.yml",
        "pyproject.toml",
        ".env.example",
        ".gitignore",
        ".dockerignore",
        ".github/workflows/ci.yml",
        "src/price_alert_bot/__main__.py",
        "src/price_alert_bot/bot.py",
        "src/price_alert_bot/config.py",
        "tests/test_bot.py",
    ]:
        assert expected in files
    leftovers = [f for f in files if "__package_name__" in (root / f).read_text("utf-8")]
    assert leftovers == []
    pyproject = (root / "pyproject.toml").read_text()
    assert "botkit @ git+https://github.com/someone/botkit.git" in pyproject
    assert "${{ matrix.python-version }}" in (root / ".github/workflows/ci.yml").read_text()
    with pytest.raises(FileExistsError):
        scaffold("price-alert-bot", dest=tmp_path, description="", author="", github_user="x")


def test_vendored_scaffold_passes_its_own_tests(tmp_path: Path) -> None:
    root = scaffold(
        "demo-bot", dest=tmp_path, description="Demo", author="T", github_user="u", vendor=True
    )
    assert (root / "src/botkit/storage.py").exists()
    assert not (root / "src/botkit/templates").exists()
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=root,
        env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    once = subprocess.run(
        [sys.executable, "-m", "demo_bot", "--once"],
        cwd=root,
        env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert once.returncode == 0, once.stderr
    hc = subprocess.run(
        [sys.executable, "-m", "botkit", "healthcheck", "--file", "data/heartbeat"],
        cwd=root,
        env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    assert hc.returncode == 0, hc.stdout + hc.stderr
