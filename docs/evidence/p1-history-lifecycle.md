# P1.3b — effective history and case lifecycle evidence (2026-12-27)

P1.3 local implementation and automated checks PASS; P1.4 SQL Server gate NOT_RUN. P1.3a browser checks previously user-confirmed. The new history UI was not independently run in a browser. User requested automated verification and commit/push rather than another manual checkpoint.

| Verification | Result |
|---|---|
| Backend pytest | PASS — 56 tests; pre-existing Starlette TestClient warning |
| Revision 0003 → 0004 with existing synthetic records, idempotent head and metadata comparison | PASS — disposable SQLite |
| T-SQL DDL preview | PASS — history filtered indexes, UTC baseline SQL; not actual SQL Server |
| Half-open customer/account/membership queries, expected versions, no backdating, one open period | PASS |
| Historical scope, revoked current membership, timezone-required and future rejection | PASS — ASGI |
| Newer verified snapshot, same-day arrears, cure ends assignment, new case on recurrence, duplicate and conflict, historical append | PASS |
| Rollback of current/history/audit and snapshot/case/assignment/audit | PASS — disposable SQLite |
| Ruff lint/format | PASS |
| Frontend client tests | PASS — 9 tests |
| ESLint, TypeScript and Vite build | PASS |
| New history UI actual browser | NOT_RUN |
| Real SQL Server concurrency, permissions, published CI | NOT_RUN |
| Git stage/commit/push | BLOCKED — git add exit 128, .git/index.lock Operation not permitted; commit/push NOT_RUN |

Backend used installed `.venv/bin/pytest -q`, Ruff lint and format checking; frontend used Node 22.23.3 with npm lint/test/build. No new dependencies. P1.3b only accepts verified facts via internal service; no fake public mutation or source integration. P2 must perform actual reconciliation and record durable job/run provenance, P3 eligibility reconciliation, P4/P5 task/PTP/outbox/DB security. The active database was not migrated, mutated or seeded by the agent. No production, cloud or real PII. See ADR 014.
