# Project status

Last updated: 2026-12-27
Current phase: P1 — Identity, SQL schema and cases
Status: IN_PROGRESS
Next slice: P1.3 — case and effective-history policy review; P1.2 local browser verification user-confirmed

## Phase progress

| Phase | Status | Next evidence |
|---|---|---|
| P0 | PASSED | Local locks, 15 backend + 2 frontend tests, lint/typecheck/build and user-confirmed browser health |
| P1 | IN_PROGRESS | P1.1 and P1.2 local checks passed, including user-confirmed browser checks; scoped cases/history and SQL Server gate pending |
| P2 | NOT_STARTED | Pipeline/reconciliation and actual Oracle view/grant tests |
| P3 | NOT_STARTED | Rule approval and allocation concurrency tests |
| P4 | NOT_STARTED | PTP/reversal and approval workflow tests |
| P5 | NOT_STARTED | DB security, scheduler and golden KPI tests |
| P6 | NOT_STARTED | Reproducible demo, benchmark and integration evidence |

## Requirement evidence

All requirement IDs are defined in docs/01-requirements.md. P0 and P1.1/P1.2 establish partial evidence only; no full requirement is passed. See [P0 local evidence](docs/evidence/p0-local.md).

| Requirement | Status | Evidence |
|---|---|---|
| F01 | IN_PROGRESS | Argon2id and opaque session auth + /me local tests; case scopes and MSSQL gate pending |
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
| F13 | IN_PROGRESS | Auth and seed append-only audit abstraction; history and DB permissions pending |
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
- [ ] P1.3 — customer/account/team history, scoped cases and audit abstraction; clarify policy before affected behavior.
- [ ] P1.4 — genuine x86-64 SQL Server integration and P1 gate.

Scope: P1.2 F01, F13, F14, N03, N04 and N10 (partial). Auth and /me only, no collection cases/customer facts, no real money or banking integration. Local persistent identity DB explicitly selected; 0002 migration needed before startup readiness. ADR 013 selects the session design.

## Changed files (P1.2)

- Backend: user-installed argon2-cffi dependency and lock; migration 0002_session, identity models/repository/service/router/schemas/seed CLI, audit models/service, core/errors.py and db readiness, main.py, auth and regression tests.
- Frontend: auth.ts, login/signed-in UI in App.tsx, styles.css, auth API client tests.
- Tooling/contracts: Makefile seed-identity target, generated contracts/openapi.json.
- Docs: README, PROJECT_STATUS, docs/04, 06, 07, 08, 09, 11, docs/adr/013-local-session.md, docs/evidence/p1-auth.md.

## Checks actually run

See [P1.2 evidence](docs/evidence/p1-auth.md), [P1.1 evidence](docs/evidence/p1-identity-schema.md), and P0 evidence.

| Check | Result |
|---|---|
| Backend regression | PASS — 41 tests, 1 pre-existing deprecation warning |
| Alembic upgrade/metadata, readiness, preview | PASS — disposable SQLite + preview; SQL Server actual NOT_RUN |
| Argon2id auth/refresh/expiry, CSRF, revocation, scope and audit correlation | PASS |
| Ruff lint and format; uv lock/install dry run | PASS |
| Frontend regression | PASS — 6 tests, ESLint, typecheck, Vite build |
| Actual browser login/cookie flow | PASS — user-reported local browser checks; not independently run by agent |
| Targeted source/lock secret pattern and diff checks | PASS (not a comprehensive scanner) |
| Git stage/commit/push | BLOCKED — git add exit 128, .git/index.lock denied; commit/push NOT_RUN |
| SQL Server/migrations/authorization and CI | NOT_RUN |
| P1 case/history and actual integration acceptance | NOT_RUN |

## Open risks and limitations

- P1.2 local checks do not demonstrate real SQL Server constraints or concurrent transactions. Audit DB permissions / external integrity verification remain P5.
- Local HTTP only; no public exposure, no production security certification. Distributed rate limit, OIDC and advanced revocation/audit hardening pending.
- User reports successful local authentication checks. No migration or seed performed on user's active file by agent.
- Case lifecycle and effective-history policy review remains required before P1.3. Prior TestClient deprecation warning remains non-failing.

## Next step

User confirmed the P1.2 local browser checks on 2026-12-27. Commit and push P1.2 from the local terminal; then proceed with P1.3 only after resolving relevant case/history policies. P1 overall remains IN_PROGRESS.
