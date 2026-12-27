# 11 — Decisions, assumptions and reference checklist

## Decisions (baseline ADRs, proposed)
| ADR | Choice | Rationale and tradeoff |
|---|---|---|
| 001 | Modular monolith | One DB transaction for workflow/state; simpler on M1. Service boundaries remain explicit. |
| 002 | SQL Server canonical plus offline SQLite demo | Native ARM64 development; SQLite does not demonstrate T-SQL/locking. Actual SQL Server CI gate. |
| 003 | Azure SQL hybrid and Oracle cloud optional | Heavy databases off laptop, desired zero cost; quotas and provider limitations, requires network. |
| 004 | Native Python+Node before optional containers | Lower memory overhead; one Colima or Podman VM for optional services. |
| 005 | CLI durable job runner before Celery | Same job domain across manual/scheduled; Celery adapter later, broker not source of truth. |
| 006 | Safe structured rule config | Business-editable deterministic behavior, no arbitrary expression evaluator. |
| 007 | Explicit history + audit/outbox | Atomic business facts, date-aware replay, observability; larger data/index cost. |
| 008 | Strict whole-batch reconciliation | Prevent incomplete data publication; operator replay required for invalid row. |
| 009 | One currency AED, Dubai business day | Simplifies portfolio domain without pretending bank contract specifics. |
| 010 | Thin original React UI | Backend/data depth matters more than complex UI. |
| 011 | Synthetic/no real delivery | No bank access, no personal data, no outbound collection. |
| 012 | No mandatory live demo | Free-tier may pause/change, recorded demo and CI sufficient to show engineering. |
| 013 | Local opaque session | Access in memory, rotating HttpOnly refresh and database digests; loopback only. See adr/013-local-session.md. |
| 014 | Case lifecycle, current-scope authorization and effective history | User confirmed first recommended policies; internal verified lifecycle and effective history implemented in P1.3b; see adr/014-case-history-policy.md. |
 
## Business assumptions to confirm before changing
- Source contracts and naming fictional; actual ICBS/AFS schemas unknown. Simulate actual Oracle views/CSV.
- Default buckets, weights, AED thresholds, DoA limits, cutoff, "one active promise", cancellation window, strict rejects and KPI denominators are portfolio policy, not bank policy. Any modification updates tests and version history.
- Scope initially single fictional organization, multiple teams. No multitenancy or banking production regulatory certification.
- All source data synthetic; no payment transfer, call center, legal collection, loan ledger or automated credit decisions.
- PTP classification based on eligible posting timestamps and source completeness; later payment is recovery only unless eligible late-arriving fact. Actual bank may use grace/holiday/currency policies; not assumed here.
- Project name IDCMS is a descriptive working name; user can rename before code.
- Repo technical English, instructions can be Indonesian; naming conventions chosen to ease review by international recruiters and AI.
 
## Platform verification links
When implementing, verify latest service support, current eligibility/pricing and exact commands. Do not provision anything or incur costs without approval. These official links were consulted for key platform choices:
- Microsoft Azure SQL Database free offer: https://learn.microsoft.com/en-us/azure/azure-sql/database/free-offer — confirm account eligibility, quota, auto-pause until allowance reset vs paid overage; selected free profile can become unavailable.
- Microsoft SQL Server on Linux support: https://learn.microsoft.com/en-us/sql/linux/install-upgrade/setup — x86-64 Linux container support; emulation not officially supported.
- Oracle Always Free Autonomous Database: https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/autonomous-always-free.html — free service and restrictions; region, network and client eligibility.
 
Additional official docs to consult at the respective implementation phase (not capability claims):
- SQL Server ledger: https://learn.microsoft.com/en-us/sql/relational-databases/security/ledger/ledger-overview
- SQL Server TDE: https://learn.microsoft.com/en-us/sql/relational-databases/security/encryption/transparent-data-encryption
- Microsoft ODBC driver: https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
- Oracle driver: https://python-oracledb.readthedocs.io/
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://docs.sqlalchemy.org/en/20/
- Celery: https://docs.celeryq.dev/
- Vault: https://developer.hashicorp.com/vault/docs
- Colima: https://github.com/abiosoft/colima
- Podman machine: https://docs.podman.io/
- GitHub Actions: https://docs.github.com/actions
 
## Honest limitations
P0 local acceptance has passed and P1.2 identity/session schema and authentication are verified on SQLite, with installed locks/checks verified and browser connectivity confirmed by the user; remote CI and independent agent TCP verification have not run successfully. No real SQL Server/Oracle instance, infrastructure, live demo, tested encryption, source integration or benchmarks have been implemented. The AI must produce and verify them per gates. Azure SQL is not identical to SQL Server standalone; do not award SQL Server-specific evidence based on Azure/SQLite alone. No cloud signup or spend performed. If a specific free tier is unavailable, stay offline for feature work and use approved CI/controlled integration environment for required proof. Never mark skipped or blocked gates complete.
