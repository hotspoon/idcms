# P1.4 — SQL Server integration gate preparation

Date: 2026-12-27. Status: IN_PROGRESS — real SQL Server gate NOT_RUN.

Baseline: P1.3b commit a1e449f on main/origin/main. Native macOS ARM64; no local x86 SQL Server runtime; pyodbc absent. No containers, paid resources, actual banking connections or active DB mutations. Attempted uv optional dependency resolution offline and online; unavailable cache and PyPI timeout. CI-only CPython 3.13 x86-64 pyodbc 5.3.0 wheel exact SHA256 verified against PyPI artifact details; install with uv and no dependencies, offline lock untouched. ODBC 18 and SQL Server 2022 Developer installed/started only on manually authorized GitHub runner; actual compatibility remains unverified.

| Check | Result |
|---|---|
| Backend regression | PASS — 58 tests, 1 explicit SQL Server integration skip, 1 pre-existing warning |
| Ruff lint and format | PASS |
| Frontend regression | PASS — 9 tests; ESLint, TypeScript and Vite build |
| Workflow YAML and bash step syntax | PASS — static checks, not GitHub execution |
| Missing integration opt-in | PASS — make target refuses execution |
| Git stage/commit/push | BLOCKED — git add exit 128, .git/index.lock Operation not permitted |
| Actual ODBC wheel/driver installation and SQL Server startup | NOT_RUN |
| Actual migration 0001–0004, seed/auth/expired access, history, constraints, CAS concurrency, rollback and replay | NOT_RUN — run manual integration workflow |
| SQL Server least-privilege database grants, indexing/query plans, procedures | Future P5 |

Run after commit/push: GitHub Actions > SQL Server P1 integration > Run workflow > main. Review included minutes first. Record workflow run URL, checked-out commit, actual SQL Server version, image ID, and test result. No real gate is satisfied by offline tests or generated SQL. The CI fixture connects only to loopback and validates developer edition/expected hostname before creating a fresh database; no existing DB reset. Timeout and cleanup are explicit. No production database profile is enabled. P1 remains IN_PROGRESS.

Official implementation references: Microsoft SQL Server container quickstart and Linux ODBC driver installation (docs/08), PyPI pyodbc 5.3.0 release artifacts.
