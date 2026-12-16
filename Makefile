.PHONY: install test lint format typecheck check build demo

install:
	pip install -e ".[dev]"

test:
	pytest --cov=botkit --cov-report=term-missing

lint:
	ruff check . && ruff format --check .

format:
	ruff format . && ruff check . --fix

typecheck:
	mypy src

check: lint typecheck test

build:
	python -m build

demo:
	rm -rf /tmp/botkit-demo && botkit new demo-bot --dir /tmp/botkit-demo --vendor --no-git
	cd /tmp/botkit-demo/demo-bot && PYTHONPATH=src python -m pytest -q && PYTHONPATH=src python -m demo_bot --once
