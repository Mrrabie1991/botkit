.PHONY: install test lint format run once docker-build docker-up docker-logs

install:
	python -m pip install -e ".[dev]"

test:
	pytest --cov=__package_name__ --cov-report=term-missing

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

run:
	python -m __package_name__

once:
	python -m __package_name__ --once

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-logs:
	docker compose logs -f --tail=100
