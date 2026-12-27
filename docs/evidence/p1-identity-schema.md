# P1.1 — Local identity schema evidence (2026-12-27)

Status: **PASSED — local slice only; P1 overall IN_PROGRESS**. No executable auth/session or case business behavior yet. Requirements: F01 (schema partial), F14 (schema partial), N03 (offline constraints partial); N02 genuine SQL Server evidence still NOT_RUN.

## Environment

- Native arm64 macOS, Python 3.13.2, existing uv lock and environment.
- User added Alembic 1.20.1 in their normal terminal; updated pyproject.toml and uv.lock preserved. Sandbox DNS to PyPI is unavailable, but installed dependency is verified.
- Git repository main/origin exists. No container, cloud DB, real banking data, or real credentials used.

## Tested behavior

| Check | Result |
|---|---|
| SQLite Alembic upgrade + re-run, metadata drift check | PASS |
| Migration on isolated temporary persistent file through actual Alembic online env | PASS; runtime cannot create missing file; explicit upgrade creates it; foreign keys enabled |
| Identity defaults, allowed role codes, uniqueness, orphan and duplicate membership, capacity/version checks | PASS |
| Forward-only downgrade refusal | PASS (no destructive operation) |
| Generated SQL Server DDL preview | PASS (dialect compilation only, not server execution) |
| Backend regression pytest | PASS — 33 tests (18 new); one pre-existing Starlette HTTPX deprecation warning |
| Ruff lint and format | PASS |
| Frontend regression: npm test, lint, typecheck, Vite build into temporary directory | PASS — 2 tests; Node 22.23.3 |
| Targeted source/lock secret pattern check, public registry source review, git diff --check | PASS (not comprehensive scanner) |
| uv sync --locked --offline --dry-run | PASS; 29 installed packages checked, no changes needed |
| Git stage/commit/push | BLOCKED — git add exit 128: .git/index.lock creation denied by sandbox; commit and push not executed |
| Real SQL Server migration/authorization, remote CI | NOT_RUN; P1.4 planned |
| Login/case/history and security gates | NOT_RUN; not implemented in P1.1 |

Migration CLI for a user-owned local demo is make migrate PROFILE=offline. Tests use an isolated in-memory or temporary SQLite database and did not create the repository's persistent database. The application never creates schema at startup. The revision is forward-only; destructive migration/reset is not authorized.

## Remaining

P1.2 requires local identity seeding and secure auth/session implementation; P1.3 needs case lifecycle, endpoint permission and effective-history review. P1.4 requires genuine SQL Server integration. No full P1 or F01/F02/F14 requirement completion claimed.
