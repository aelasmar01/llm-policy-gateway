PYTHON ?= uv run

.PHONY: lint typecheck test fmt run docker-up docker-down migrate policy-test promptfoo loadtest

lint:
	uv run ruff check .

typecheck:
	uv run mypy .

test:
	uv run pytest -q

fmt:
	uv run ruff check . --fix
	uv run ruff format .

run:
	uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

docker-up:
	docker compose up --build

docker-down:
	docker compose down -v

migrate:
	uv run alembic upgrade head

policy-test:
	docker run --rm -v $$PWD/policies:/policies openpolicyagent/opa:latest test /policies -v

promptfoo:
	npx promptfoo eval -c promptfoo/promptfooconfig.yaml

loadtest:
	k6 run loadtests/gateway.js