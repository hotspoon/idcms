# Project status

Last updated: 2026-12-27
Current phase: P1 — Identity, SQL schema and cases
Status: IN_PROGRESS
Next slice: P1.3b — effective history and verified-snapshot lifecycle; P1.3a scoped case reads locally tested and user-confirmed

## Phase progress

| Phase | Status | Next evidence |
|---|---|---|
| P0 | PASSED | Local locks, 15 backend + 2 frontend tests, lint/typecheck/build and user-confirmed browser health |
| P1 | IN_PROGRESS | P1.1/P1.2 verified locally; P1.3a case reads passed automated and user-confirmed browser checks; history, lifecycle and SQL Server gates pending |
| P2 | NOT_STARTED | Pipeline/reconciliation and actual Oracle view/grant tests |
| P3 | NOT_STARTED | Rule approval and allocation concurrency tests |
| P4 | NOT_STARTED | PTP/reversal and approval workflow tests |
| P5 | NOT_STARTED | DB security, scheduler and golden KPI tests |
| P6 | NOT_STARTED | Reproducible demo, benchmark and integration evidence |

## Requirement evidence

All requirement IDs are defined in docs/01-requirements.md. P0 and P1.1/P1.2 establish partial evidence only; no full requirement is passed. See [P0 local evidence](docs/evidence/p0-local.md).

| Requirement | Status | Evidence |
|---|---|---|
| F01 | IN_PROGRESS | Argon2id, opaque sessions, /me and scoped case list/detail local checks; MSSQL gate pending |
| F02 | IN_PROGRESS | Synthetic customer/account/snapshot and masked scoped cases; contact notes, as-of and lifecycle pending |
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
| F13 | IN_PROGRESS | Auth, seed and case read audit; effective history and DB permissions pending |
| F14 | IN_PROGRESS | Identity and case schema migrations plus T-SQL preview; actual SQL Server tests NOT_RUN |
| F15 | NOT_STARTED | — |
| F16 | NOT_STARTED | — |
| F17 | NOT_STARTED | — |
| F18 | NOT_STARTED | — |
| F19 | NOT_STARTED | — |
| F20 | NOT_STARTED | — |
| N01 | IN_PROGRESS | Native ARM64 lock/install consistency, ASGI/SQLite and user-confirmed UI health |
| N02 | NOT_STARTED | — |
| N03 | IN_PROGRESS | Offline FK/unique/check constraint tests; canonical transactional proof pending |
| N04 | IN_PROGRESS | Local auth deny tests, CSRF and redaction tests; broader security gate pending |
| N05 | NOT_STARTED | — |
| N06 | IN_PROGRESS | Minimal readiness/failure signal and UI check; structured logging/jobs later |
| N07 | IN_PROGRESS | README setup commands, placeholder settings; recovery later |
| N08 | IN_PROGRESS | Unit CI configuration written; local lint/test/build pass; remote CI NOT_RUN |
| N09 | NOT_STARTED | — |
| N10 | IN_PROGRESS | Versioned health/auth/me routes and updated OpenAPI; business contracts later |

## Current slice and decisions

P0 local gate passed; see [P0 evidence](docs/evidence/p0-local.md).
- [x] P1.1 — local identity foundation: Alembic revision 0001, five identity tables, explicit offline persistent DB, migration and constraint tests.
- [x] P1.2 — local seeded identity, auth/session, login and me UI implemented; local checks passed, manual browser checks user-confirmed.
- [ ] P1.3 — customer/account/team history, scoped cases and audit abstraction.
  - [x] P1.3a — case schema, synthetic seed, scoped read API and queue UI; automated local checks passed and browser case visibility user-confirmed.
  - [ ] P1.3b — effective history, verified-snapshot lifecycle transitions and audit of changes; manual browser verification.
- [ ] P1.4 — genuine x86-64 SQL Server integration and P1 gate.

Scope: P1.3a F01, F02, F13, F14, N03, N04, N10 (partial). Local synthetic read-only cases and assignments, no live ingestion, money movement or banking integration. Revision 0003_cases required for persistent readiness. ADR 013 remains the session design.

## Changed files (P1.3a)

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

See [P1.3a evidence](docs/evidence/p1-cases-read.md), [P1.2 evidence](docs/evidence/p1-auth.md), [P1.1 evidence](docs/evidence/p1-identity-schema.md), and P0 evidence.

| Check | Result |
|---|---|
| Backend regression | PASS — 50 tests, 1 pre-existing deprecation warning |
| Alembic upgrade/metadata, readiness, preview | PASS — disposable SQLite + preview; SQL Server actual NOT_RUN |
| Argon2id auth/refresh/expiry, CSRF, revocation, scope and audit correlation | PASS |
| Ruff lint and format | PASS — installed locked environment; uv cache blocked in agent sandbox, direct .venv tools used |
| Frontend regression | PASS — 8 tests, ESLint, typecheck, Vite build |
| Actual browser login/cookie flow | PASS — user-reported P1.2 checks; P1.3a case visibility PASS — user-reported; not independently run by agent |
| Scoped case reads, pagination, cross-team and assignment revocation, filtered unique constraints | PASS — disposable SQLite; SQL Server actual NOT_RUN |
| Targeted source/lock secret pattern and diff checks | PASS (not a comprehensive scanner) |
| P1.2 Git commit/push | PASS — user pushed; verified local HEAD and origin/main both at 23033e2 |
| SQL Server/migrations/authorization and CI | NOT_RUN |
| P1 case/history and actual integration acceptance | NOT_RUN |

## Open risks and limitations

- P1.2 local checks do not demonstrate real SQL Server constraints or concurrent transactions. Audit DB permissions / external integrity verification remain P5.
- Local HTTP only; no public exposure, no production security certification. Distributed rate limit, OIDC and advanced revocation/audit hardening pending.
- User reports successful local authentication checks. No migration or seed performed on user's active file by agent.
- Case lifecycle and effective-history policies confirmed; mutations and as-of history remain P1.3b. Prior TestClient deprecation warning remains non-failing.

## Next step

P1.2 browser verification and push confirmed on 2026-12-27. User selected the first recommended option for all three P1.3 policies. See ADR 014. P1.3a implementation is locally tested, including user-confirmed case visibility on 2026-12-27; P1.3 remains IN_PROGRESS.

- P1.3a browser case visibility confirmed by user. Commit and push the P1.3a changes from the normal local terminal before the next slice.
- P1.3b: half-open effective history and atomic changes, as-of queries using current permissions, verified snapshot cure/reopen-as-new transition and audit. PTP/tasks remain P4.
- P1.4: real SQL Server integration and full phase gate. No agent migration or seed on user's active file.
