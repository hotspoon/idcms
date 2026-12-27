# P1.4 — SQL Server integration gate preparation

Date: 2026-12-27. Status: IN_PROGRESS — two real SQL Server gates FAILED; BIT syntax fix awaiting rerun.

Baseline: P1.3b commit a1e449f on main/origin/main. Native macOS ARM64; no local x86 SQL Server runtime; pyodbc absent. No containers, paid resources, actual banking connections or active DB mutations. Attempted uv optional dependency resolution offline and online; unavailable cache and PyPI timeout. CI-only CPython 3.13 x86-64 pyodbc 5.3.0 wheel exact SHA256 verified against PyPI artifact details; install with uv and no dependencies, offline lock untouched. ODBC 18 and SQL Server 2022 Developer installed/started only on manually authorized GitHub runner; actual compatibility remains unverified.

| Check | Result |
|---|---|
| Backend regression | PASS — 60 tests, 1 explicit SQL Server integration skip, 1 pre-existing warning |
| Ruff lint and format | PASS |
| Frontend regression | PASS — 9 tests; ESLint, TypeScript and Vite build |
| Workflow YAML and bash step syntax | PASS — static checks, not GitHub execution |
| Missing integration opt-in | PASS — make target refuses execution |
| Git commit/push | PASS — local HEAD/origin/main at 0b18a4b |
| Offline GitHub Actions | PASS — user-reported [run #6](https://github.com/hotspoon/idcms/actions/runs/52067791011), 35s; Node 20 action deprecation warning non-failing |
| Actual ODBC wheel/driver installation and SQL Server startup | PASS — user-reported SQL Server Developer Edition (64-bit), 16.0.4335.5 |
| Actual migration 0001–0004, seed, readiness, login | PASS — reached case-list assertion in user-reported CI output |
| Actual scoped case list | FAILED — HTTP 503 rather than 200; native cause was not captured |
| Actual later scope/history/constraints/CAS/rollback/replay | NOT_RUN — prior assertion stopped suite |
| Compatibility fix regression | PASS — 59 local tests, T-SQL compilation confirms LEFT JOIN without CASE/EXISTS |
| Case query compatibility fix commit/push | PASS — verified HEAD/origin/main at de0c5fb |
| Second actual gate (de0c5fb) | FAILED — collector-a case list, SQLSTATE 42000/native 102 |
| BIT equality fix regression | PASS — 60 local tests; T-SQL compilation asserts both enabled predicates use = 1 |
| BIT equality fix commit/push | BLOCKED — git add exit 128, .git/index.lock Operation not permitted |
| SQL Server least-privilege database grants, indexing/query plans, procedures | Future P5 |

Run after commit/push: GitHub Actions > SQL Server P1 integration > Run workflow > main. Review included minutes first. Record workflow run URL, checked-out commit, actual SQL Server version, image ID, and test result. No real gate is satisfied by offline tests or generated SQL. The CI fixture connects only to loopback and validates developer edition/expected hostname before creating a fresh database; no existing DB reset. Timeout and cleanup are explicit. No production database profile is enabled. P1 remains IN_PROGRESS.

Official implementation references: Microsoft SQL Server container quickstart and Linux ODBC driver installation (docs/08), PyPI pyodbc 5.3.0 release artifacts.

First run failure analysis: the compiled list query used bound result expressions in a CASE with correlated EXISTS. Replaced with a nullable active-assignment LEFT JOIN, relying on the unique active-assignment index for row cardinality. Current team, assignment, case status and time filters are preserved. This is a suspected compatibility fix, not a proven root cause. The integration fixture logs statement operation, SQLSTATE and native numeric error codes only, so subsequent failures can be diagnosed without exposing raw credentials, SQL bind values or public API error details. Actual SQL Server rerun is mandatory.

## Second real gate and BIT predicate fix

User-provided CI log for de0c5fba7705ddc71ccc13e282aadceaaa7a36c5: SQL Server Developer 16.0.4335.5, ODBC 18.7.2.1, pyodbc 5.3.0, SQLAlchemy 2.1.10. Container image ID: sha256:99b1966006c4502b5646298f4950ad7f4793e91fa3f0d5d8b66f5a168cc27982. Initial CONNECT SQLSTATE 08001/native 26 was transient; the runner connected and reached the case scope check. SELECT for collector-a reported SQLSTATE 42000/native 102 and HTTP 503. The previous LEFT JOIN fix did not resolve this gate.

Compilation of IdentityRepository.active_actor membership selection reproduced invalid T-SQL BIT comparisons (team_member.enabled IS 1 and team.enabled IS 1). Both now use equality with SQLAlchemy true(), emitted as = 1; SQLite behavior and authorization logic are unchanged. No schema change. The new regression tests compilation of the production query helper. The exact failing SQL statement was not logged in the second run, so real CI must confirm this diagnosis. A CI-only diagnostic prints the parameterized SELECT template on error 102 without bound values. Local backend result: 60 passed, 1 integration skipped, 1 existing TestClient warning; Ruff lint and format checks passed.
