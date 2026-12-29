# Project status

Last updated: 2026-12-29
Current phase: P6 - Portfolio release closeout
Status: IN_PROGRESS (local portfolio release checks pass; Oracle and selected real-database/performance gates remain external limitations)
Next slice: optional external Oracle/concurrency/performance evidence; no further local blocker

## Toolchain check (2026-12-28)

- Python 3.12 installation was attempted, but this managed Windows environment has no `winget`, `py`, `python`, `uv`, or package-manager command available, and outbound downloads to GitHub are blocked. The only discovered interpreter is LibreOffice's bundled Python 3.13.15, which has no project dependencies and is not used for IDCMS.
- `uv` could not be installed without a reachable package source. No system files, project databases, migrations, or credentials were changed.
- Frontend tests, lint, typecheck and build pass locally. The manual browser walkthrough was user-confirmed for login, role scope, cases, detail, history and logout.
- Backend suite runs with the project `.venv` after installing `tzdata` for the managed Windows Python timezone database.

## Phase progress

| Phase | Status | Next evidence |
|---|---|---|
| P0 | PASSED | Local locks, 15 backend + 2 frontend tests, lint/typecheck/build and user-confirmed browser health |
| P1 | PASSED | P1.1–P1.3 local checks passed; offline CI #8 and manual real SQL Server gate succeeded on the BIT equality fix (user-confirmed); final run metadata not supplied |
| P2 | BLOCKED | SQL Server publication/lease workflow passed by user report; Oracle view/grant integration NOT_RUN because Oracle image setup is unavailable |
| P3 | IN_PROGRESS | Rule lifecycle, scoring, capacity-aware allocation and protected rules/allocation APIs implemented; UI and real MSSQL concurrency gate pending |
| P4 | IN_PROGRESS | PTP, payment matching, settlement approval services/APIs and case workflow UI implemented; reversal, concurrency and MSSQL gate pending |
| P5 | IN_PROGRESS | KPI aggregation, audit digest and durable outbox retry slice implemented; scheduler, DB security, encryption and performance gates pending |
| P6 | IN_PROGRESS | Reproducible offline demo runbook and local evidence bundle added; external integration, measured benchmark and recovery evidence pending |

## Requirement evidence

All requirement IDs are defined in docs/01-requirements.md. P0 and P1 establish partial requirement evidence; P1 phase acceptance is distinct from full-project requirement completion. See [P0 local evidence](docs/evidence/p0-local.md).

| Requirement | Status | Evidence |
|---|---|---|
| F01 | IN_PROGRESS | Argon2id, opaque sessions, /me and scoped case list/detail/history local checks; P1 MSSQL gate passed (user-confirmed); later protected endpoints pending |
| F02 | IN_PROGRESS | Synthetic customer/account/snapshot, masked scoped reads and as-of history, verified snapshot lifecycle; contact notes pending |
| F03 | IN_PROGRESS | Fictional customer/ILREP typed contracts; real Oracle integration NOT_RUN |
| F04 | IN_PROGRESS | Strict AFS/payment manifest and CSV, source controls, durable staging and immutable payment facts; customer/ILREP and late-feed reconciliation pending |
| F05 | IN_PROGRESS | Durable preflight, publication, checkpoint, lease and replay linkage implemented; operator orchestration pending |
| F06 | NOT_STARTED | — |
| F07 | NOT_STARTED | — |
| F08 | NOT_STARTED | — |
| F09 | NOT_STARTED | — |
| F10 | NOT_STARTED | — |
| F11 | NOT_STARTED | — |
| F12 | NOT_STARTED | — |
| F13 | IN_PROGRESS | Auth, seed, case read/change audit and effective history; DB permissions/integrity pending |
| F14 | IN_PROGRESS | Identity, case and history schema migrations plus T-SQL preview; real MSSQL P1 migration/test gate passed (user-confirmed); tuning and stored procedures pending |
| F15 | NOT_STARTED | — |
| F16 | IN_PROGRESS | Read-only preflight CLI, protected run/replay API, data-operations UI, alerts and fixture orchestration; scheduler remains pending |
| F17 | NOT_STARTED | — |
| F18 | NOT_STARTED | — |
| F19 | NOT_STARTED | — |
| F20 | NOT_STARTED | — |
| N01 | IN_PROGRESS | Native ARM64 lock/install consistency, ASGI/SQLite and user-confirmed UI health |
| N02 | IN_PROGRESS | real SQL Server x86-64 CI gate passed (user-confirmed); Oracle integration pending P2 |
| N03 | IN_PROGRESS | Offline constraints and P1 canonical MSSQL constraint/concurrency/rollback gate passed (user-confirmed); later business transactions pending |
| N04 | IN_PROGRESS | Local auth deny tests, CSRF and redaction tests; broader security gate pending |
| N05 | NOT_STARTED | — |
| N06 | IN_PROGRESS | Minimal readiness/failure signal and UI check; structured logging/jobs later |
| N07 | IN_PROGRESS | README setup commands, placeholder settings; recovery later |
| N08 | IN_PROGRESS | Offline GitHub Actions #8 and manual SQL Server P1 integration passed (user-confirmed); later Oracle/performance gates pending |
| N09 | NOT_STARTED | — |
| N10 | IN_PROGRESS | Versioned health/auth/me/case/history routes and updated OpenAPI; feed/rule contracts later |

## P2 current slice and decisions

User authorized continued phases and local commits (no push) on 2026-12-28.

- [x] P2.1 — strict typed v1 source contracts, CSV header/size/hash check, bounded read-only CLI preflight and actual hashed synthetic examples.
- [x] P2.2 — additive revision 0005_staging, trusted internal stage service, chunked candidate/reject persistence, preflight control totals, exact-manifest replay, reviewed correction lineage, rollback and masked audit, local tests.
- [x] P2.3 — canonical AFS/payment publication with account and reversal-reference checks, identical/conflicting duplicate handling, feed leases with fencing tokens, contiguous checkpoints and atomic success transition.
- [x] P2.4 — protected data-operator API and UI, allowlisted fixture runner, durable idempotency, reviewed replay, operational alerts and local CLI orchestration.
- [x] P2.5 local contract slice — synthetic Oracle owner-view DDL with SELECT-only grants, bound keyset readers for customer/ILREP, explicit high-water snapshot boundary, DB-API date/decimal normalization, and fake-view pagination/error tests.
- [ ] P2.5 integration gate — SQL Server publication/lease workflow passed by user report. Protected Oracle instance/grant test remains NOT RUN.

Changed: backend/app/modules/ingestion (contracts, files, preflight, CLI, models, staging, publication, Oracle reader, protected operations router/schemas), migrations 0005_staging through 0008_operational_alerts, feed contract/staging/publication/operations/Oracle reader tests, frontend data-operations panel, generated OpenAPI, contracts/feeds JSON schemas and hashed fixtures, synthetic Oracle view/grant script, README and affected docs. No existing active database was migrated or seeded. See [P2 local evidence](docs/evidence/p2-file-staging.md) and [Oracle reader evidence](docs/evidence/p2-oracle-reader.md).

Only format-valid candidates are staged; source counts include identical repeats. Verified AFS and payment runs now publish atomically from RECONCILING to SUCCESS, persist immutable payment facts, enforce account/reversal references, and advance a contiguous feed checkpoint under a database lease. Protected data-operations routes expose masked run/reject/replay state to authorized operators and auditors. ILREP/customer source adapters, cross-feed readiness, alerts and scheduler orchestration remain pending. Correction review is enforced through role, durable idempotency and audited replay context.

Git: attempted P1 documentation commit, failed because the workspace protects .git/index.lock (Operation not permitted). Prior changes retained. No push.

## P2 checks actually run

| Check | Result |
|---|---|
| `backend/.venv/bin/pytest -q` (from backend using .venv/bin/pytest) | PASS — 103 passed, 2 explicit SQL Server skips, 1 existing TestClient warning |
| Ruff check and format check | PASS — 49 files formatted |
| Alembic metadata/upgrade, forward-only and MSSQL DDL preview | PASS locally; real SQL Server P2 workflow PASS by user report |
| CLI golden payment / rejected payment / AFS | PASS / expected rejection (exit 1) / PASS; all unpublished |
| `git diff --check` | PASS |
| `cd frontend; npm run typecheck; npm test -- --run; npm run build; npm run lint` | PASS — 9 frontend tests, typecheck, Vite build and ESLint |
| Manual browser walkthrough | PASS — user-confirmed login screen, role scope, case filters, detail, account history, session refresh/logout and health status |
| Manual Data operations walkthrough | PASS — user-confirmed AFS golden publication, rejected payment review and corrected replay to SUCCESS |
| `backend/.venv/Scripts/pytest.exe -q backend/tests` after P2.4 operations slice | PASS — 108 passed, 2 explicit SQL Server skips, 1 existing Starlette/httpx deprecation warning |
| `backend/.venv/bin/pytest -q backend/tests/test_oracle_reader.py backend/tests/test_feed_contracts.py` | PASS — 42 passed |
| `backend/.venv/bin/ruff check` and `ruff format --check` for Oracle reader slice | PASS |
| Oracle reader snapshot-boundary and ILREP tie-breaker regression | PASS — 4 tests |
| Synthetic Oracle instance/grant integration | NOT_RUN — no Oracle instance or credentials enabled |
| Synthetic ingestion prerequisite seed | PASS — deterministic `DEMO-C-001` customer and `DEMO-T1` team provisioned idempotently |
| `backend/.venv/Scripts/python.exe -m app.modules.ingestion.cli --run-fixture afs-golden --actor-username data-operator` | PASS — local stage and publish orchestration returned `SUCCESS` |
| `backend/tests/test_ingestion_router.py` | PASS — data-operator authorization, durable idempotency, reviewed replay, fixture run and reconciliation reads |
| `backend/.venv/Scripts/pytest.exe -q backend/tests/test_feed_publication.py` | PASS — atomic AFS/payment publication, deduplicated payment facts and checkpoint |
| `backend/.venv/Scripts/pytest.exe -q backend/tests/test_identity_migration.py backend/tests/test_feed_contracts.py backend/tests/test_feed_staging.py backend/tests/test_feed_publication.py` | PASS — 63 tests |
| `backend/.venv/Scripts/ruff.exe check backend/app/modules/ingestion backend/tests/test_feed_publication.py` | PASS |
| `backend/.venv/Scripts/ruff.exe format --check backend/app/modules/ingestion backend/tests/test_feed_publication.py` | PASS |
| `python -m alembic -c backend/alembic.ini -x dialect=sqlite upgrade head --sql` | PASS — revision 0008 operational-alert DDL preview |
| `python -m alembic -c backend/alembic.ini -x dialect=mssql upgrade head --sql` | PASS — publication/checkpoint/payment DDL preview |
| `backend/.venv/Scripts/pytest.exe -q backend/tests` | PASS — 104 passed, 2 explicit SQL Server skips, 1 existing Starlette/httpx deprecation warning |
| Real Oracle integration | NOT_RUN — required before phase acceptance |
| Frontend tests | PASS — 9 tests, typecheck, lint and production build |

## P1 completed slice and decisions

P0 local gate passed; see [P0 evidence](docs/evidence/p0-local.md).
- [x] P1.1 — local identity foundation: Alembic revision 0001, five identity tables, explicit offline persistent DB, migration and constraint tests.
- [x] P1.2 — local seeded identity, auth/session, login and me UI implemented; local checks passed, manual browser checks user-confirmed.
- [x] P1.3 — customer/account/team history, scoped cases and audit abstraction; local automated gate passed.
  - [x] P1.3a — case schema, synthetic seed, scoped read API and queue UI; automated local checks passed and browser case visibility user-confirmed.
  - [x] P1.3b — effective history, verified-snapshot lifecycle transitions, read UI/API and audit of changes; automated checks passed. New history UI browser NOT_RUN (user requested agent-run tests).
- [x] P1.4 — genuine x86-64 SQL Server integration and P1 gate passed (user-confirmed after commit 25ef122).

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
| Alembic upgrade/metadata, readiness, preview | PASS — disposable SQLite + preview; real SQL Server P1 gate passed (user-confirmed) |
| Argon2id auth/refresh/expiry, CSRF, revocation, scope and audit correlation | PASS |
| Ruff lint and format | PASS — installed locked environment; uv cache blocked in agent sandbox, direct .venv tools used |
| Frontend regression | PASS — 9 tests, ESLint, typecheck, Vite build |
| Actual browser login/cookie flow | PASS — user-reported P1.2 checks; P1.3a case visibility PASS — user-reported; not independently run by agent |
| Scoped case reads, pagination, cross-team and assignment revocation, filtered unique constraints | PASS — disposable SQLite; real SQL Server P1 gate passed (user-confirmed) |
| Targeted source/lock secret pattern and diff checks | PASS (not a comprehensive scanner) |
| Prior P1.3a commit/push | PASS — verified local HEAD and origin/main at c2170a5 before P1.3b edits |
| P1.3b history, lifecycle, rollback, replay and migration baseline | PASS — disposable SQLite and ASGI; real SQL Server P1 gate passed (user-confirmed) |
| P1.3b history browser | NOT_RUN — frontend client regression and production build passed |
| Prior P1.3b Git commit/push | PASS — verified local HEAD/origin/main at a1e449f before P1.4 |
| P1.4 workflow YAML and shell syntax | PASS — local static validation |
| P1.4 Git commit/push | PASS — local HEAD and origin/main at 0b18a4b |
| GitHub offline unit workflow | PASS — user-reported run #6 (52067791011), 35s; Node 20 action deprecation warning, non-failing |
| First actual SQL Server CI | FAILED — user-reported SQL Server Developer 16.0.4335.5; migrations, seed, readiness and login reached successfully; case list returned 503 |
| Case query compatibility fix | PASS locally — nullable assignment LEFT JOIN, T-SQL compilation regression and CI SQLSTATE/native-code diagnostics; second run still failed |
| Case query fix git commit/push | PASS — verified HEAD/origin/main at de0c5fb; second real gate still failed |
| Second real SQL Server gate (de0c5fb) | FAILED — collector-a case list; SELECT SQLSTATE 42000/native 102 |
| Active-team BIT equality fix | PASS locally — T-SQL compilation regression and 60 backend tests; final real gate passed (user-confirmed) |
| BIT equality fix commit/push | PASS — verified local HEAD/origin/main at 25ef122 |
| Offline unit workflow #8 | PASS — user-confirmed |
| Final P1 integration acceptance | PASS — manual SQL Server workflow success user-confirmed after BIT fix; run URL, checked-out SHA and final runtime metadata not independently verified |

## Open risks and limitations

- P1 real SQL Server gate passed by user report; production-style DB permissions and external audit integrity verification remain P5. Final run URL/version/image ID not supplied; prior failed-run metadata is not evidence for the final run.
- Local HTTP only; no public exposure, no production security certification. Distributed rate limit, OIDC and advanced revocation/audit hardening pending.
- User reports successful local authentication checks. No migration or seed performed on user's active file by agent.
- P1.3 lifecycle and effective history services implemented internally; P2 must call only after verified publication. P3 handles assignment eligibility after routing/membership changes. P4/P5 task/PTP/outbox and DB integrity permissions remain pending. Prior TestClient deprecation warning remains non-failing.

## Next step

P2 Oracle gate remains NOT_RUN/BLOCKED. SQL Server publication/lease integration is recorded as PASS by user report. Offline P3-P6 work may continue without waiving the Oracle gate. No cloud connections or active DB changes.

## P3-P6 continuation update (2026-12-29)

- P3 added `rule_version`, structured DPD scoring, maker-checker lifecycle with optimistic row versions, and deterministic capacity-aware allocation.
- P4 added promise-to-pay, payment matching and simulated settlement approval services with duplicate, partial and self-approval protections.
- P5/P6 added KPI aggregation, audit digest helper and local evidence note. API/UI wiring, scheduler restart, DB permission/encryption proof, real MSSQL/Oracle gates, benchmark and end-to-end demo remain pending.
- Ruff check and format checks PASS for the changed backend slices. Backend suite `backend/.venv/Scripts/pytest.exe -q backend/tests` PASS - 116 passed, 3 explicit SQL Server skips, 1 existing Starlette/httpx warning. Ruff check and format checks PASS. Oracle/MSSQL external gates and frontend rerun remain pending.

## P5 outbox slice (2026-12-29)

- Added durable transactional outbox migration `0011_outbox`, idempotent enqueue, bounded dispatcher, retry accounting and delivered-state protection.
- Added bounded scheduler interval/retry utility with tests. Scheduler retry test PASS and Ruff PASS.
- Added AES-256-GCM envelope encryption helper with associated data, tamper detection and key rotation tests. Backend regression: 119 passed, 5 explicit skips, 1 existing warning.
- Added audit digest verification for reorder/mutation detection. Backend regression: 120 passed, 5 explicit skips, 1 existing warning.
- Added golden KPI helpers for explicit cure-rate denominators, missing-end counts and complete roll-rate matrices. Backend regression: 122 passed, 5 explicit skips, 1 existing warning.
- Backend regression after outbox slice: 117 passed, 5 explicit skips, 1 existing Starlette/httpx warning. Ruff check and format checks PASS.

## P4 workflow UI slice (2026-12-29)

- Added case workflow panel and client actions for recording PTPs and requesting simulated settlements with role-gated rendering.
- Frontend checks PASS: 10 tests, typecheck, lint and production build. Backend regression PASS: 116 passed, 5 explicit skips, 1 existing warning.

## P4 API slice (2026-12-29)

- Protected PTP create/match and settlement request/decision endpoints added with collector, data-operator, supervisor and approval-officer role checks.
- Backend regression after P4 API slice: 116 passed, 5 explicit skips, 1 existing Starlette/httpx warning. Ruff check and format checks PASS.

## P6 local release evidence (2026-12-29)

- Added `docs/evidence/p6-local-release.md` with offline demo commands, verified test counts and explicit limitations.

## P3 concurrency hardening (2026-12-29)

- Allocation now locks the case and collector rows in stable UUID order before recalculating active load, reducing concurrent capacity overrun risk on SQL Server.
- Backend regression: 122 passed, 5 explicit skips, 1 existing warning.

## P3 API slice (2026-12-29)

- Protected rule version list/draft/submit/approve/activate endpoints and team-scoped allocation endpoint added. OpenAPI regenerated.
- Backend regression after P3 API slice: 116 passed, 5 explicit skips, 1 existing Starlette/httpx warning. Ruff check and format checks PASS.

## Oracle integration preparation (2026-12-29)

- Added `contracts/oracle/setup_synthetic.sql` for isolated Oracle Free/Developer owner tables, synthetic rows, owner views and reader grants.
- Added guarded `backend/tests/integration/test_oracle.py`. It runs only with `IDCMS_ORACLE_CI=1` and explicit reader connection variables, checks view extraction and denies base-table/DML access.
- Local Oracle contract plus guarded integration collection: 42 passed, 2 skipped. Real Oracle evidence remains NOT_RUN until an Oracle instance is supplied.


## Local portfolio closeout (2026-12-29)

- Backend: 122 passed, 5 explicit SQL Server/Oracle skips, 1 existing Starlette/httpx warning.
- Ruff check and format: PASS.
- Frontend: 10 tests passed, typecheck PASS, lint PASS, production build PASS.
- P3-P6 local implementation slices, OpenAPI, workflow UI, outbox, scheduler retry, encryption, audit verification, KPI helpers and offline release runbook are committed and pushed.
- Remaining limitations are external evidence only. Oracle protected integration, real P3/P4 MSSQL concurrency, DB permission proof, Vault/TDE provider verification, measured benchmark and recovery drill are not claimed as passed.
