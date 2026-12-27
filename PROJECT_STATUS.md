# Project status

Last updated: 2026-12-27
Current phase: P1 — Identity, SQL schema and cases
Status: IN_PROGRESS
Next slice: P1.4 — actual SQL Server gate failed twice at case-list read; BIT syntax fix prepared, rerun required

## Phase progress

| Phase | Status | Next evidence |
|---|---|---|
| P0 | PASSED | Local locks, 15 backend + 2 frontend tests, lint/typecheck/build and user-confirmed browser health |
| P1 | IN_PROGRESS | P1.1–P1.3 local implementation and checks passed; P1.4 actual SQL Server startup/migration/seed passed, gate failed at scoped case list; rerun pending |
| P2 | NOT_STARTED | Pipeline/reconciliation and actual Oracle view/grant tests |
| P3 | NOT_STARTED | Rule approval and allocation concurrency tests |
| P4 | NOT_STARTED | PTP/reversal and approval workflow tests |
| P5 | NOT_STARTED | DB security, scheduler and golden KPI tests |
| P6 | NOT_STARTED | Reproducible demo, benchmark and integration evidence |

## Requirement evidence

All requirement IDs are defined in docs/01-requirements.md. P0 and P1.1–P1.3 establish partial evidence only; no full requirement is passed. See [P0 local evidence](docs/evidence/p0-local.md).

| Requirement | Status | Evidence |
|---|---|---|
| F01 | IN_PROGRESS | Argon2id, opaque sessions, /me and scoped case list/detail/history local checks; MSSQL gate pending |
| F02 | IN_PROGRESS | Synthetic customer/account/snapshot, masked scoped reads and as-of history, verified snapshot lifecycle; contact notes pending |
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
| F13 | IN_PROGRESS | Auth, seed, case read/change audit and effective history; DB permissions/integrity pending |
| F14 | IN_PROGRESS | Identity, case and history schema migrations plus T-SQL preview; actual migrations reached successfully; full SQL Server gate incomplete |
| F15 | NOT_STARTED | — |
| F16 | NOT_STARTED | — |
| F17 | NOT_STARTED | — |
| F18 | NOT_STARTED | — |
| F19 | NOT_STARTED | — |
| F20 | NOT_STARTED | — |
| N01 | IN_PROGRESS | Native ARM64 lock/install consistency, ASGI/SQLite and user-confirmed UI health |
| N02 | IN_PROGRESS | x86-64 SQL Server Developer 16.0.4335.5 started; two gates failed on case-list HTTP 503; second captured SQLSTATE 42000/native 102; rerun pending |
| N03 | IN_PROGRESS | Offline FK/unique/check constraint tests; canonical transactional proof pending |
| N04 | IN_PROGRESS | Local auth deny tests, CSRF and redaction tests; broader security gate pending |
| N05 | NOT_STARTED | — |
| N06 | IN_PROGRESS | Minimal readiness/failure signal and UI check; structured logging/jobs later |
| N07 | IN_PROGRESS | README setup commands, placeholder settings; recovery later |
| N08 | IN_PROGRESS | Offline GitHub Actions PASS (user-reported run #6, commit 0b18a4b); SQL Server CI failed twice at case-list read (user-reported); BIT syntax fix awaiting rerun |
| N09 | NOT_STARTED | — |
| N10 | IN_PROGRESS | Versioned health/auth/me/case/history routes and updated OpenAPI; feed/rule contracts later |

## Current slice and decisions

P0 local gate passed; see [P0 evidence](docs/evidence/p0-local.md).
- [x] P1.1 — local identity foundation: Alembic revision 0001, five identity tables, explicit offline persistent DB, migration and constraint tests.
- [x] P1.2 — local seeded identity, auth/session, login and me UI implemented; local checks passed, manual browser checks user-confirmed.
- [x] P1.3 — customer/account/team history, scoped cases and audit abstraction; local automated gate passed.
  - [x] P1.3a — case schema, synthetic seed, scoped read API and queue UI; automated local checks passed and browser case visibility user-confirmed.
  - [x] P1.3b — effective history, verified-snapshot lifecycle transitions, read UI/API and audit of changes; automated checks passed. New history UI browser NOT_RUN (user requested agent-run tests).
- [ ] P1.4 — genuine x86-64 SQL Server integration and P1 gate. Workflow and integration test implemented; real CI execution required.

Scope: P1.3 F01, F02, F13, F14, N03, N04, N10 (partial). Synthetic case reads and trusted internal verified-snapshot/history change services; no public mutations or live ingestion, money movement or banking integration. Revision 0004_history required for persistent readiness. ADR 013 remains the session design; ADR 014 governs case/history behavior.

## Changed files (P1.4)

- `.github/workflows/mssql.yml`: manually triggered Ubuntu x86-64 SQL Server Developer container, ODBC 18, ephemeral masked password, loopback port, bounded runtime, cleanup and recorded image ID.
- `backend/requirements-mssql-ci.txt`: exact CPython 3.13 Linux x86-64 pyodbc wheel hash, installed with uv only in integration runner; existing offline uv.lock unchanged (PyPI inaccessible in sandbox).
- `backend/tests/integration/test_mssql.py`: real SQL Server gate covering migrations, legacy baseline, seeded auth/scope, pagination, expiry, filtered unique indexes, composite FK, decimal, optimistic history concurrency, cure/rollback/replay and forward-only downgrade.
- `backend/app/main.py`: explicit test-mode injected engine, actual readiness revision; normal app remains offline only.
- Makefile and relevant docs/evidence.

## Prior changed files (P1.3b)

- Backend: history models/services, trusted change context/audit, snapshot/lifecycle service, case history route and schemas, seed baselines, migration 0004_history and regression tests; readiness now expects 0004.
- Frontend: Account history as-of control and API client, tests and styles.
- Docs: README, status, ADR 014, database/workflow/API/test/decision specs, evidence; OpenAPI regenerated.

## Prior changed files (P1.3a)

- Backend: cases models, seed, scoped repository/service/router/schemas; forward-only migration 0003_cases; readiness and contract tests.
- Frontend: case API client, queue/status filtering/detail, scoped navigation, tests and styles.
- Tooling: Makefile seed-cases, generated contracts/openapi.json.
- Docs: README, status, policy and database/API/test/plan/decision specs, evidence.

## Prior changed files (P1.2)

- Backend: user-installed argon2-cffi dependency and lock; migration 0002_session, identity models/repository/service/router/schemas/seed CLI, audit models/service, core/errors.py and db readiness, main.py, auth and regression tests.
- Frontend: auth.ts, login/signed-in UI in App.tsx, styles.css, auth API client tests.
- Tooling/contracts: Makefile seed-identity target, generated contracts/openapi.json.
- Docs: README, PROJECT_STATUS, docs/04, 06, 07, 08, 09, 11, docs/adr/013-local-session.md, docs/evidence/p1-auth.md.

## Checks actually run

See [P1.3b evidence](docs/evidence/p1-history-lifecycle.md), [P1.3a evidence](docs/evidence/p1-cases-read.md), [P1.2 evidence](docs/evidence/p1-auth.md), [P1.1 evidence](docs/evidence/p1-identity-schema.md), and P0 evidence.

| Check | Result |
|---|---|
| Backend regression | PASS — 60 tests, 1 SQL Server gate explicitly skipped, 1 pre-existing deprecation warning |
| Alembic upgrade/metadata, readiness, preview | PASS — disposable SQLite + preview; SQL Server actual NOT_RUN |
| Argon2id auth/refresh/expiry, CSRF, revocation, scope and audit correlation | PASS |
| Ruff lint and format | PASS — installed locked environment; uv cache blocked in agent sandbox, direct .venv tools used |
| Frontend regression | PASS — 9 tests, ESLint, typecheck, Vite build |
| Actual browser login/cookie flow | PASS — user-reported P1.2 checks; P1.3a case visibility PASS — user-reported; not independently run by agent |
| Scoped case reads, pagination, cross-team and assignment revocation, filtered unique constraints | PASS — disposable SQLite; SQL Server actual NOT_RUN |
| Targeted source/lock secret pattern and diff checks | PASS (not a comprehensive scanner) |
| Prior P1.3a commit/push | PASS — verified local HEAD and origin/main at c2170a5 before P1.3b edits |
| P1.3b history, lifecycle, rollback, replay and migration baseline | PASS — disposable SQLite and ASGI; real SQL Server NOT_RUN |
| P1.3b history browser | NOT_RUN — frontend client regression and production build passed |
| Prior P1.3b Git commit/push | PASS — verified local HEAD/origin/main at a1e449f before P1.4 |
| P1.4 workflow YAML and shell syntax | PASS — local static validation |
| P1.4 Git commit/push | PASS — local HEAD and origin/main at 0b18a4b |
| GitHub offline unit workflow | PASS — user-reported run #6 (52067791011), 35s; Node 20 action deprecation warning, non-failing |
| Actual SQL Server CI | FAILED — user-reported SQL Server Developer 16.0.4335.5; migrations, seed, readiness and login reached successfully; case list returned 503 |
| Case query compatibility fix | PASS locally — nullable assignment LEFT JOIN, T-SQL compilation regression and CI SQLSTATE/native-code diagnostics; actual rerun pending |
| Case query fix git commit/push | PASS — verified HEAD/origin/main at de0c5fb; second real gate still failed |
| Second real SQL Server gate (de0c5fb) | FAILED — collector-a case list; SELECT SQLSTATE 42000/native 102 |
| Active-team BIT equality fix | PASS locally — T-SQL compilation regression and 60 backend tests; actual rerun pending |
| BIT equality fix commit/push | BLOCKED — git add exit 128, .git/index.lock Operation not permitted |
| Final P1 integration acceptance | NOT_RUN — P1.4 |

## Open risks and limitations

- P1.2 local checks do not demonstrate real SQL Server constraints or concurrent transactions. Audit DB permissions / external integrity verification remain P5.
- Local HTTP only; no public exposure, no production security certification. Distributed rate limit, OIDC and advanced revocation/audit hardening pending.
- User reports successful local authentication checks. No migration or seed performed on user's active file by agent.
- P1.3 lifecycle and effective history services implemented internally; P2 must call only after verified publication. P3 handles assignment eligibility after routing/membership changes. P4/P5 task/PTP/outbox and DB integrity permissions remain pending. Prior TestClient deprecation warning remains non-failing.

## Next step

P1.4 second real gate (de0c5fb) still returned 503 for collector-a after startup/migrations/seed/login. New diagnostics captured SELECT SQLSTATE 42000/native 102 (syntax error). Compiling the active-team membership query revealed invalid T-SQL BIT predicates IS 1; changed both enabled predicates to equality with true(), which compiles to = 1. No authorization semantics changed. A regression test checks the generated T-SQL; the CI-only diagnostic now prints the parameterized SELECT template on error 102 without bind values. The exact failing statement was not captured in the second run; the actual SQL Server rerun must verify the diagnosis. Commit/push, then open GitHub Actions > SQL Server P1 integration > Run workflow (main). Confirm included runner minutes and record exact commit, workflow URL, SQL Server version/image ID and result. SQLite or SQL compilation alone cannot satisfy this gate.

The default app stays offline; no hybrid/Azure connection, no real bank data, no changes to the user's active database. SA is scoped to the disposable CI fixture only; production-style DB roles/grants and stored procedure/tuning evidence remain P5. No P2 before the gate report and explicit user approval.
