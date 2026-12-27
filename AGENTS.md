# AGENTS.md — IDCMS coding agent instructions

## Mission
Implement ONE original enterprise portfolio project, IDCMS, against this blueprint. Work incrementally using the requirement IDs in docs/01-requirements.md and acceptance gates in docs/09-implementation-plan.md. This is a synthetic demonstration, never a real bank deployment.

## Before any code
- Read README.md, docs/01-requirements.md, docs/02-architecture.md, docs/09-implementation-plan.md and all documents relevant to the next milestone.
- Inspect repository files, git status, existing implementation/tests and any nested AGENTS.md before editing. Follow applicable repository rules; do not discard existing user changes.
- Select the next incomplete milestone using PROJECT_STATUS.md if present; otherwise start P0. Describe the limited scope, files and verification commands. Ask only for genuine blockers or consequential choices.
- Create/update PROJECT_STATUS.md with phase, requirement IDs, tasks, tested evidence, open risks and next steps. Mark complete only on passing gates; report NOT RUN/SKIPPED truthfully.
- If the blueprint conflicts with a higher-priority user instruction or another specification, ask before changing business behavior. Record accepted architecture changes in docs/adr/ and update contracts/tests/traceability together.

## Constraints
- Target MacBook Air M1 8 GB, macOS, ARM64. Prefer native Python/Node for local work; use one lightweight Colima OR Podman VM if necessary; no Docker Desktop required, no simultaneous Podman and Colima, no required x86 emulation.
- Canonical SQL dialect is T-SQL / MSSQL. Azure SQL is the lightweight remote development option; real SQL Server Developer on Linux x86-64 CI is an explicit gate. SQLite offline is a reduced-fidelity functional adapter ONLY; never claim equivalence for SQL Server types, locks, procedures, indexing, temporal history, encryption, or ledger.
- No paid resource creation, non-free configuration, cloud signup, credential changes, connecting to real banking systems, public exposure, destructive migration or deletion without explicit user approval. Do not run cloud integration tests automatically; gate with explicit opt-in and caps.
- Implement with Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic. Use typed service/repository boundaries, synchronous SQLAlchemy sessions, bounded worker concurrency; no heavyweight frameworks without justified ADR.
- Use pyodbc / Microsoft ODBC Driver and python-oracledb Thin subject to capability check on current platform. Preserve native ARM64; prefer cloud or CI over emulation. Pin mutually compatible versions after smoke tests; do not guess versions.
- React + TypeScript + Vite UI is minimal. Tailor for operational workflows; no unnecessary animations, copied proprietary UI, or decorative screens. Business authority lives server-side.
- Start with single-process CLI jobs plus durable run records; later Celery/Redis behind same runner interface. Do not introduce Kubernetes, Kafka, Elasticsearch, distributed microservices, mandatory Grafana, or extra state stores.
- No real customer information, company credentials, scraped data or outbound contact. Use deterministic fake IDs and names; emails use example.invalid, phone numbers are non-routable placeholders. Never copy/log raw owner credentials, wallet files or personally identifying data.

## Coding conventions
- Suggested layout in docs/02-architecture.md; modules own their services and data operations. Handlers validate schema and auth context, call service layer, and map results. Do not bury business logic in routes, UI, ORM event hooks or scripts.
- Domain objects/services accept explicit actor and business-date/clock context; tests freeze clocks. UTC storage, Asia/Dubai calculations; Decimal and SQL DECIMAL(19,2) for AED, no floating-point money. JSON money is a string. Use UUID internal identifiers; preserve unique external keys.
- Use parameterized queries, bindings and approved identifier lists; never string-interpolate input into SQL. Avoid eval/exec or dynamic Python/SQL in rules; structured operators only.
- Server-side RBAC plus record/team scope on every protected read and write (including exports, jobs, status endpoints). No trust in role/team/header supplied by client. Deny by default; no cross-scope object leakage.
- Use explicit transaction boundaries; critical updates, state transitions and audit/outbox records commit together. Optimistic version checks for mutations; protect capacity, payment matching and approval races with DB transactional locks/constraints. Never rely solely on Redis locks for correctness.
- Updates must be idempotent; unique source keys, event IDs, batch fingerprints and persisted run IDs. Reject inconsistent duplicates; implement retry-safe transitions. Do not advance a watermark on unreconciled failure.
- Audit is append-only with separate DB permissions. Prefer append-only ledger where supported and externally anchored digests; do not promise absolute immutability against database administrators. Never log secrets or full PII.
- No in-place alteration of approved rules or historical effective periods; version changes, close prior validity and preserve decision references. Never permit self-approval or approval of stale payload versions.
- Keep migrations revisioned, reviewed, ordered and dialect-aware; do not auto-create production tables from ORM startup. Destructive migrations need approval and recovery plan. Use reversible or documented forward-only migrations.
- Config via validated env/settings; .env.example placeholders only. Secrets via Vault/provider secret manager; no committed tokens/keys. Dev Vault is not production Vault. Separate app, ingestion, migration, audit and reporting privileges.
- Use Ruff format/lint, type checking where useful, pytest unit/integration tests, frontend lint/typecheck/test. Tests must not silently substitute mocks for required integration gate.
- Prefer scoped edits and simple code. Keep dependencies minimal. Add docstrings around invariants, not obvious code. No dead placeholder endpoints marked implemented, no broad exception swallowing.
- API contract: /api/v1, consistent problem errors, pagination, idempotency, If-Match for concurrent writes as specified. Update OpenAPI and contract tests alongside changes.

## Testing and completion
- Implement tests for success, invalid data, forbidden access, duplicates, concurrency, boundary times, partial failures and reversals where relevant.
- Run the fastest relevant checks before broad suite. Then run affected integration gate if available. For SQL Server-specific behavior, require real SQL Server CI evidence. For Oracle views and read-only grants, require real Oracle integration evidence before marking complete.
- Never invent benchmark numbers, cloud availability, compliance certification or test results. Use deterministic seed, documented environment and exact measured metrics.
- Every milestone: update README run instructions and PROJECT_STATUS.md; provide changed files, tests actually executed (with status), limitations and next milestone. Do not make commits, push, publish or deploy without user authorization.

## Safe AI workflow
1. Plan next small vertical slice; implement only that slice.
2. Add test(s) first or with implementation, using blueprint invariants.
3. Run tests / lint / type check and inspect diffs.
4. Verify auth, data integrity, no secrets, migrations, documentation.
5. Stop at milestone boundary and report; ask before proceeding to next large phase.
