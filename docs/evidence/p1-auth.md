# P1.2 — Offline local authentication evidence (2026-12-27)

Status: local implementation checks PASS; user-reported local browser checks PASS. P1 phase IN_PROGRESS. Requirements F01 (partial), F13 (partial), F14 (partial), N03/N04/N10 (partial). Actual SQL Server integration remains NOT_RUN.

## Implementation

- User installed argon2-cffi 25.1.0 in normal terminal; lock and installed environment retained. Alembic revision 0002 adds hashed opaque sessions and safe append-only audit service.
- P1.2 uses ADR 013. Explicit per-user fixture seed CLI, user-entered password, no reset or credential logging. No seed command or migration executed on user's persistent database by agent; tests used temporary SQLite.
- Protected /me resolves enabled identity and membership from database, no role/team headers trusted. Login/refresh use CSRF protection; refresh rotates both hashes using CAS and absolute expiry, logout terminally revokes session. Error/validation details sanitized; correlation IDs match auth audit for tested denied login.

## Actual verification

| Check | Result |
|---|---|
| Backend pytest | PASS — 41 tests (8 new auth tests); 1 pre-existing Starlette TestClient HTTPX deprecation warning |
| Migration 0001 → 0002 retains existing user; latest-revision readiness | PASS, disposable SQLite |
| Login, password hash/digests, forged role header, enabled scope and user deactivation | PASS |
| Invalid credentials/token, validation redaction, CSRF, expiry/absolute expiry, stale refresh, immediate access rotation, logout | PASS |
| Sequential stale CAS simulated through separate ORM sessions; terminal revocation; error/audit trace correlation | PASS (SQLite only; not MSSQL concurrency) |
| Migration metadata comparison, T-SQL preview including ISJSON | PASS (preview only) |
| Ruff lint and format | PASS |
| uv sync --locked --offline --dry-run | PASS — 33 installed packages, no changes needed |
| Node frontend tests | PASS — 6 tests, API client behavior |
| ESLint, TypeScript, Vite production build | PASS |
| Browser actual login and cookie flow | PASS — user confirmed local checks on 2026-12-27 (sign-in, invalid credentials, reload/session and sign-out); not independently run by agent |
| Targeted source/lock secret pattern and diff checks | PASS (not a comprehensive scanner) |
| Git stage/commit/push | BLOCKED — git add exit 128, .git/index.lock creation denied; commit/push NOT_RUN |
| Real SQL Server, DB audit permissions, published CI | NOT_RUN |
 
No real PII, cloud, credentials or container started. No production exposure; local demo only. Rate limiting, OIDC, advanced audit permissions and full case auth remain future gates. No claims that SQLite proves T-SQL types/locks/permissions.
