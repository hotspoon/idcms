.PHONY: setup dev dev-api dev-web test lint typecheck build openapi migrate migration-sql
PROFILE ?= offline

setup:
	cd backend && uv sync --locked
	cd frontend && npm ci --no-audit --no-fund

dev:
	@test "$(PROFILE)" = offline || (echo "Only offline profile is enabled"; exit 1)
	$(MAKE) -j2 dev-api dev-web PROFILE=$(PROFILE)

dev-api:
	@test "$(PROFILE)" = offline || (echo "Only offline profile is enabled"; exit 1)
	cd backend && uv run --locked --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

dev-web:
	@test "$(PROFILE)" = offline || (echo "Only offline profile is enabled"; exit 1)
	cd frontend && npm run dev

test:
	cd backend && uv run --locked --no-sync pytest
	cd frontend && npm test

lint:
	cd backend && uv run --locked --no-sync ruff check .
	cd backend && uv run --locked --no-sync ruff format --check .
	cd frontend && npm run lint

typecheck:
	cd frontend && npm run typecheck

build:
	cd frontend && npm run build

openapi:
	cd backend && uv run --locked --no-sync python -c 'import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))' > ../contracts/openapi.json.tmp && mv ../contracts/openapi.json.tmp ../contracts/openapi.json

# Explicit local creation/upgrade only; app startup never creates a schema.
migrate:
	@test "$(PROFILE)" = offline || (echo "Only offline migrations are enabled"; exit 1)
	cd backend && DATABASE_URL=sqlite+pysqlite:///data/idcms.sqlite uv run --locked --no-sync alembic -x create=true upgrade head

migration-sql:
	cd backend && uv run --locked --no-sync alembic -x dialect=mssql upgrade head --sql

.PHONY: seed-identity
seed-identity:
	@test "$(PROFILE)" = offline || (echo "Only offline synthetic seeding is supported"; exit 1)
	@test -n "$(USERNAME)" || (echo "Usage: make seed-identity USERNAME=collector-a"; exit 1)
	cd backend && DATABASE_URL=sqlite+pysqlite:///data/idcms.sqlite uv run --locked --no-sync python -m app.modules.identity.seed "$(USERNAME)"

.PHONY: seed-cases
seed-cases:
	@test "$(PROFILE)" = offline || (echo "Only offline synthetic seeding is supported"; exit 1)
	cd backend && DATABASE_URL=sqlite+pysqlite:///data/idcms.sqlite uv run --locked --no-sync python -m app.modules.cases.seed

.PHONY: integration-mssql
integration-mssql:
	@test "$$IDCMS_MSSQL_CI" = 1 || (echo "Explicit IDCMS_MSSQL_CI=1 required on isolated Linux x86-64 runner"; exit 1)
	cd backend && uv run --locked --no-sync pytest -q -s tests/integration/test_mssql.py
