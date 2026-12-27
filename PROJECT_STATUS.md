# Project status

Last updated: 2026-12-27
Current phase: P1 — Identity, SQL schema and cases
Status: IN_PROGRESS
Next slice: P1.2 — local seeded identity and secure session lifecycle

## Phase progress

| Phase | Status | Next evidence |
|---|---|---|
| P0 | PASSED | Local locks, 15 backend + 2 frontend tests, lint/typecheck/build and user-confirmed browser health |
| P1 | IN_PROGRESS | P1.1 local schema passed; auth/session, scoped cases, history and SQL Server gate pending |
| P2 | NOT_STARTED | Pipeline/reconciliation and actual Oracle view/grant tests |
| P3 | NOT_STARTED | Rule approval and allocation concurrency tests |
| P4 | NOT_STARTED | PTP/reversal and approval workflow tests |
| P5 | NOT_STARTED | DB security, scheduler and golden KPI tests |
| P6 | NOT_STARTED | Reproducible demo, benchmark and integration evidence |

## Requirement evidence

All requirement IDs are defined in docs/01-requirements.md. P0 and P1.1 establish partial evidence only; no full requirement is passed. See [P0 local evidence](docs/evidence/p0-local.md).

| Requirement | Status | Evidence |
|---|---|---|
| F01 | IN_PROGRESS | Identity schema migrated and tested; no authentication/session yet |
| F02 | NOT_STARTED | — |
| F03 | NOT_STARTED | — |
| F04 | NOT_STARTED | — |
| F05 | NOT_STARTED | — |
| F06 | NOT_STARTED | — |
| F07 | NOT_STARTED | — |
| F08 | NOT_STARTED | — |
| F09 | NOT_STARTED | — |
| F10 | NOT_STARTED | — |
| F11 | NOT_STARTED | — |
| F12 | NOT_STARTED | — |
| F13 | NOT_STARTED | — |
| F14 | IN_PROGRESS | Identity migration and T-SQL preview; actual SQL Server tests NOT_RUN |
| F15 | NOT_STARTED | — |
| F16 | NOT_STARTED | — |
| F17 | NOT_STARTED | — |
| F18 | NOT_STARTED | — |
| F19 | NOT_STARTED | — |
| F20 | NOT_STARTED | — |
| N01 | IN_PROGRESS | Native ARM64 lock/install consistency, ASGI/SQLite and user-confirmed UI health |
| N02 | NOT_STARTED | — |
| N03 | IN_PROGRESS | Offline FK/unique/check constraint tests; canonical transactional proof pending |
| N04 | NOT_STARTED | — |
| N05 | NOT_STARTED | — |
| N06 | IN_PROGRESS | Minimal readiness/failure signal and UI check; structured logging/jobs later |
| N07 | IN_PROGRESS | README setup commands, placeholder settings; recovery later |
| N08 | IN_PROGRESS | Unit CI configuration written; local lint/test/build pass; remote CI NOT_RUN |
| N09 | NOT_STARTED | — |
| N10 | IN_PROGRESS | Versioned health routes and generated OpenAPI; business contracts later |

## Current slice and decisions

P0 local gate passed; see [P0 evidence](docs/evidence/p0-local.md).
- [x] P1.1 — local identity foundation: Alembic revision 0001, five identity tables, explicit offline persistent DB, migration and constraint tests.
- [ ] P1.2 — seeded identity, auth/session, login and me UI.
- [ ] P1.3 — customer/account/team history, scoped cases and audit abstraction; clarify policy before affected behavior.
- [ ] P1.4 — genuine x86-64 SQL Server integration and P1 gate.

Scope: F01, F14, N03 (partial). No actual auth, seed data, case logic, history mutation, or protected routes added. Default P0 health remains in-memory. Persistent offline file explicitly selected; app cannot create it. Initial migration is forward-only; no destructive migration authorized.

## Changed files (P1.1)

- Backend: pyproject.toml and uv.lock (user's Alembic install), alembic.ini, migrations/env.py, migrations/script.py.mako, migrations/versions/0001_identity.py, app/core/{config,db,models}.py, app/modules/identity/models.py and package initializers, tests/test_identity_migration.py.
- Tooling: .env.example, Makefile.
- Docs: README.md, PROJECT_STATUS.md, docs/04-database.md, docs/08-development-and-deployment.md, docs/09-implementation-plan.md, docs/11-decisions-and-assumptions.md, docs/evidence/p1-identity-schema.md.

## Checks actually run

See [P1.1 evidence](docs/evidence/p1-identity-schema.md) and P0 evidence.

| Check | Result |
|---|---|
| Alembic 1.20.1 installed, lock dry run | PASS |
| Local identity migration/constraints and SQL Server preview | PASS — 18 new pytest cases |
| Full backend regression | PASS — 33 tests, 1 pre-existing deprecation warning |
| Ruff lint and format | PASS |
| Frontend regression: 2 tests, ESLint, typecheck, build | PASS |
| Targeted source/lock secret scan and diff check | PASS |
| Git add/commit/push | BLOCKED — .git/index.lock creation denied; commit/push NOT_RUN |
| SQL Server migration/authorization and CI | NOT_RUN |
| P1 authentication, case/history and integration acceptance | NOT_RUN (later slices) |

## Open risks and limitations

- P1.1 is local evidence only; SQL Server UUID/type/index/lock/permission behavior remains unproven. SQLite collation and enforcement differ.
- P1 auth/session and effective-dated history review must precede affected implementations. No role grant writes or credential generation yet.
- Prior TestClient HTTPX deprecation warning remains non-failing.
- Git main/origin now exists; sandbox denies .git/index.lock creation. User can stage, commit and push the verified P1.1 checkpoint from their normal terminal. Remote CI status not independently verified. No cloud/container started.

## Next step

Continue P1.2 after local P1.1 review. Use make migrate PROFILE=offline to initialize the ignored offline database when desired. P1 must not be marked passed until actual SQL Server and scoped case/auth gates pass.
