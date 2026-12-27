# P1.3a — scoped local case reads (2026-12-27)

Status: automated local checks PASS; user-reported browser case visibility PASS, P1.3b pending, P1 overall IN_PROGRESS.

User approved ADR 014 and had pushed P1.2 at commit 23033e2. New forward-only revision 0003_cases was generated against disposable SQLite, reviewed and tested with metadata comparison and T-SQL preview. No migration or seed executed on the user's active file.

| Check | Result |
|---|---|
| Backend pytest | PASS — 50 tests; one pre-existing Starlette TestClient warning |
| Disposable migration, metadata and SQL Server DDL preview | PASS — SQLite + SQL preview only |
| Scope, forbidden detail/cursor, pagination, filter, masked decimals, current assignment/membership revocation, audit trace | PASS |
| One open case and one active assignment; cross-account snapshot FK | PASS — SQLite |
| Ruff lint/format | PASS |
| Node 22.23.3 client/health/auth tests | PASS — 8 tests |
| ESLint and TypeScript/Vite build | PASS |
| User browser on P1.3a | PASS — user confirmed case visibility matched expectations on 2026-12-27; not independently run by agent |
| Real SQL Server concurrency, grants and CI | NOT_RUN |
| History/as-of and automated lifecycle | NOT_RUN — implementation pending P1.3b |

Backend ran `.venv/bin/pytest -q`, `.venv/bin/ruff check .`, and formatter via the already installed environment; uv cache access in the agent sandbox was blocked, so no dependency install/lock changes were needed. Frontend ran npm lint/test/build with native Node 22 selected. Generated OpenAPI matched contract in backend suite. No cloud, production or real PII. Fixture provenance is not verified feed ingestion. Contact/score/assignment mutations remain future work. Cursor sorts current snapshot DPD, and anchors are re-authorized; no cross-request snapshot consistency claim. Actual SQL Server and independent browser checks remain pending.
