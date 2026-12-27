.PHONY: setup dev dev-api dev-web test lint typecheck build openapi migrate migration-sql
PROFILE ?= offline

setup:
	cd backend && uv sync --locked
	cd frontend && npm ci --no-audit --no-fund

dev:
	@test "$(PROFILE)" = offline || (echo "P0 supports offline only"; exit 1)
	$(MAKE) -j2 dev-api dev-web PROFILE=$(PROFILE)

dev-api:
	@test "$(PROFILE)" = offline || (echo "P0 supports offline only"; exit 1)
	cd backend && uv run --locked --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

dev-web:
	@test "$(PROFILE)" = offline || (echo "P0 supports offline only"; exit 1)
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
	@test "$(PROFILE)" = offline || (echo "P1.1 supports offline migrations only"; exit 1)
	cd backend && DATABASE_URL=sqlite+pysqlite:///data/idcms.sqlite uv run --locked --no-sync alembic -x create=true upgrade head

migration-sql:
	cd backend && uv run --locked --no-sync alembic -x dialect=mssql upgrade head --sql
