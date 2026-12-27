# 02 — System architecture

## 2.1 System context
One modular monolith with distinct web and job-runner entrypoints, one authoritative operational data store and external read-only simulated sources. No distributed transaction with source systems.

```mermaid
flowchart LR
    collector["Collector / Supervisor"] --> portal["IDC Admin Web"]
    maker["Rule Maker / Checker"] --> portal
    dataop["Data Operator / Auditor"] --> portal
    portal -->|HTTPS JSON| api["IDC FastAPI"]
    api --> db[("SQL Server / Azure SQL")]
    jobs["Scheduled Job Runner"] --> db
    oracle[("Oracle: ICBS-like views")] -->|SELECT only| jobs
    afs["AFS CSV extract"] --> jobs
    payment["Payment posting CSV"] --> jobs
    jobs --> mock["Mock alert sink"]
    api --> vault["Secrets provider"]
    jobs --> vault
    db --> views["Scoped reporting views"]
    views --> bi["Power BI optional"]
```

## 2.2 Deployment / containers
Daily development starts with the offline profile. When explicitly selected, hybrid runs API and UI natively on Mac; only Redis (when needed) is in a local ARM64 VM. A compose profile can containerize web/worker, but do not run native and container copies together. Offline skips both cloud DBs; CI tests genuine SQL Server.

```mermaid
flowchart TB
    subgraph mac["MacBook Air M1 · 8 GB"]
        browser["Browser localhost"]
        web["React / Vite native"]
        api["FastAPI native · 1 worker"]
        cli["Python CLI / Job Runner"]
        offline[("SQLite demo adapter")]
        csv["Synthetic fixtures / emulated source"]
        subgraph vm["Optional Colima OR Podman ARM64 VM"]
            redis[("Redis")]
            celery["Celery worker / beat optional"]
            vault["Vault dev optional"]
            celery --> redis
        end
        browser --> web --> api
        cli --> csv
        cli -. offline only .-> offline
        api -. offline only .-> offline
    end
    subgraph cloud["Optional free cloud development"]
        mssql[("Azure SQL · canonical dialect")]
        ora[("Oracle Autonomous · simulated ICBS")]
    end
    api -->|TLS hybrid| mssql
    cli -->|TLS hybrid| mssql
    cli -->|TCPS or wallet as required| ora
    celery -->|TLS hybrid| mssql
    celery -->|TCPS if enabled| ora
    api -. optional .-> vault
    cli -. optional .-> vault
    subgraph ci["GitHub Actions Linux x86-64"]
        tests["Pytest integration"]
        realdb[("SQL Server Developer")]
        tests --> realdb
    end
```
Choose one DB mode per environment using explicit settings. Never silently fall back to SQLite on an Azure SQL error. Source adapters can separately choose fixtures or genuine Oracle. SQL Server Developer is for development/testing, not a production license.

## 2.3 Application components
```mermaid
flowchart TD
    routes["REST routes / schemas"] --> auth["Auth / RBAC / scope"]
    routes --> domain["Application use cases"]
    trigger["CLI / optional Celery tasks"] --> runner["Durable job runner"]
    runner --> domain
    domain --> cust["Customers / cases"]
    domain --> ing["Ingestion / reconciliation"]
    domain --> rules["Rules / segmentation"]
    domain --> alloc["Allocation"]
    domain --> ptp["PTP / matching"]
    domain --> approval["Approvals / settlements"]
    domain --> ops["Escalation / reporting"]
    domain --> audit["Audit / outbox"]
    ing --> adapters["Oracle / CSV source adapters"]
    cust --> repo["Repositories / transaction unit"]
    ing --> repo
    rules --> repo
    alloc --> repo
    ptp --> repo
    approval --> repo
    ops --> repo
    audit --> repo
    repo --> sql[("Operational database")]
```

### Responsibility boundaries
- Identity: credentials, user roles/team skills, scope checks. A local seeded auth provider is replaceable with OIDC; internal role/team links remain authoritative.
- Cases: authoritative normalized customer, account, report-date snapshot, contact tasks and timeline. Do not modify source facts from UI.
- Ingestion: fetch, stage, validate, reconcile, publish, reject records, replay and watermarks. Domain actions consume only published facts.
- Rules: safe typed configuration, version lifecycle, effective windows, evaluate/explain with immutable snapshot and policy ID.
- Allocation: eligibility, deterministic ranks, capacity reservation, assignment history; transactional apply.
- PTP: promises, payment matching, classification, event-sourced status history (not full system event sourcing).
- Approvals: generic request/decision state machine, DoA validation, business action transition.
- Audit/outbox: write alongside changes; asynchronous notification/monitoring separate.
- Reporting: SQL views, effective date snapshots and explicit KPI denominator; no PII in BI layer.

Cross-module changes flow through services, not HTTP calls within the monolith. Dependency direction: interface -> application -> domain; infrastructure implements domain/application interfaces.

## 2.4 Runtime responsibilities and job dependencies
```mermaid
flowchart TD
    schedule["Trigger by business date"]
    schedule --> C["Ingest ICBS customers"]
    C --> A["Ingest AFS accounts"]
    A --> L["Ingest ICBS ILREP loans"]
    L --> G{"Required snapshots published?"}
    G -->|No| alert["Alert / wait for replay"]
    G -->|Yes| P["Ingest payment postings"]
    P --> H{"Watermark verified through cutoff?"}
    H -->|No| alert
    H -->|Yes| S["Segment / priority score"]
    S --> AL["Allocate eligible cases"]
    P --> M["Match PTP payment events"]
    M --> E["Classify due promises / escalate"]
    AL --> K["Snapshot reporting"]
    E --> K
    K --> X["Daily summary"]
```
By default execute this DAG serially with one runner for constrained local resources. Each step uses a durable batch/run key. Domain jobs depend on committed, reconciled source snapshots; no job guesses a successful dependency.

## 2.5 Planned repository layout
```text
idcms/
├── AGENTS.md
├── README.md
├── START-HERE.md
├── PROJECT_STATUS.md              # living progress; initialized before P0
├── docs/                          # existing specification; add adr/ + evidence/
├── contracts/                     # source and rule examples; add schemas
├── backend/
│   ├── pyproject.toml
│   ├── lockfile                   # choose uv/pip-tools in P0, one lock strategy
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                   # config, auth, clock, errors, db, observability
│   │   ├── modules/
│   │   │   ├── identity/
│   │   │   ├── cases/
│   │   │   ├── ingestion/
│   │   │   ├── rules/
│   │   │   ├── allocation/
│   │   │   ├── ptp/
│   │   │   ├── approvals/
│   │   │   ├── tasks/
│   │   │   ├── audit/
│   │   │   └── reporting/
│   │   ├── adapters/               # source, secrets, notifications
│   │   └── jobs/                   # job registry, CLI, Celery adapter
│   └── tests/{unit,integration,contract,security}/
├── frontend/{src,tests,package.json}
├── infra/{compose.yaml,sqlserver,oracle,vault}
├── scripts/{seed,benchmark,verify}
├── .github/workflows/
├── .env.example
├── .gitignore
└── Makefile
```
Inside each domain module use only appropriate files (domain.py, schemas.py, service.py, repository.py, models.py, router.py). Avoid empty boilerplate for all modules, premature generic repositories or duplicate abstractions.

## 2.6 Key architecture tradeoffs
- Modular monolith: shared DB atomicity, fewer services; modular boundaries prevent coupling.
- Canonical SQL Server + offline adapter: portable development vs reduced offline fidelity, addressed by real integration gates.
- Transactional outbox: prevents lost post-commit notifications; delivery is at-least-once so sink must dedup.
- Explicit effective history (not replacing audit with current values): deterministic historical decisions.
- Scheduler may stop with laptop; persisted checkpoints, late schedules and manual catch-up are mandatory. No claim of 24/7 processing until actually hosted.
