# 01 — Requirements and scope

## Objective
Provide a credible end-to-end portfolio implementation of the vacancy requirements: secure backend, SQL Server/Oracle competence, resilient data pipelines, configurable collection rules, allocation, PTP, delegated approvals, audit and KPI reporting. All data and institutions are fictional.

## Actors and access model
| Actor | Scope | Responsibilities |
|---|---|---|
| Collector | Assigned accounts only | View masked account, log contact, create/confirm/cancel/supersede PTP subject to policy, request settlement |
| Team supervisor | Own teams | View team cases, run allocation dry-run/apply within authorized teams, override with reason, approve within delegated limit (not own request) |
| Rule maker | Global rules | Draft and submit version; simulate impacts; cannot approve |
| Rule checker | Global rules | Approve/reject submitted version; schedule activation; no self-approval |
| Approval officer | Authorized team and authority tier | Decide settlement and exceptional requests; no self-approval |
| Data operator | Global simulated feeds | Inspect runs/rejects, request replay, reconcile; no arbitrary SQL or changing payment facts |
| Auditor | Read-only authorized global view | Read audit and history; masked fields; no mutation |
| Platform admin | Identity/config operational scope | Manage roles/team membership; does not automatically gain access to business data or approvals |
| Service identity | Specific operation | Schedulers, ingest workers, outbox dispatch; limited scopes; never interactive |

A person can hold multiple roles; separation-of-duty checks apply to actor identity, regardless of roles. Role assignment changes are themselves audited. Team scope derived from persisted memberships; collector scope from active assignment; never from request arguments. For public demo, viewers receive read-only access to synthetic snapshot only; full writable demo is local/private.

## Functional requirements
| ID | Requirement | Minimum acceptance evidence |
|---|---|---|
| F01 | Authenticate and authorize all protected API operations | Expired/invalid token rejected; role and cross-team/assignment tests |
| F02 | Customer/account/loan snapshot and contact notes | Stable external keys, masked reads, scoped case list, as-of snapshot |
| F03 | Oracle ICBS-like customer and ILREP loan views | Real Oracle integration test using least-privilege SELECT account; mock test separately |
| F04 | AFS extract + payment postings file ingest | Valid, bad, duplicate, late and reversal scenarios |
| F05 | Scheduled extract/load, validation, recon, reject queue, alerts | Repeat/retry safe, totals match, failed batch blocks publish and checkpoint |
| F06 | Configurable rules with validated DSL and effective versions | Rule author UI/API, preview, concurrent activation protection, no release needed |
| F07 | Maker-checker workflow | Distinct actor, frozen submitted payload, stale decision rejected |
| F08 | DPD, delinquency segment and priority score | Boundary tests, dated snapshots, explainable factors, active rule ID |
| F09 | Deterministic assignment respecting skill/language/capacity/continuity | Eligible candidates only; no duplicates/capacity overrun under concurrent apply |
| F10 | Promise to pay + payment matching | Pending/active/due lifecycle, kept/partial/broken, late/reversal tests, no double counting |
| F11 | Reminders, escalation, alarms | Deduplicated outbox events and task queue; safe mock sink |
| F12 | Delegation of authority and settlement workflow | Tier boundaries, expired delegation, rejection, no self-approval, no money movement |
| F13 | Effective-dated history and append-only audit | As-of query, permissions test, integrity verification, before/after diffs |
| F14 | SQL Server design, tuning, indexes and stored procedures | MSSQL CI migration/test, query plans, before/after measurements |
| F15 | TDE and column-level encryption | Document provider capability + verified config; encrypted field tamper/rotation tests |
| F16 | REST and file interfaces, scheduler monitoring | OpenAPI, feed contracts, run dashboard, retry/backoff, alerts |
| F17 | Vault secrets + scoped non-interactive identities | No committed secrets; dev Vault adapter test; DB role/grant evidence |
| F18 | Reporting KPIs and Power BI-ready read views | Golden fixture hand-calculation; scoped non-PII reporting views |
| F19 | Future SMS/email/document adapters | Mock channels and documented interfaces; no real delivery/storage vendor required |
| F20 | Settlements and collection strategies | Simulated decisions/approved terms only, auditable strategies; no core lending mutation |

## Nonfunctional requirements
| ID | Requirement and planned acceptance target |
|---|---|
| N01 | Offline reproducible small demo, native ARM64 on M1 8 GB; no mandatory internet after dependencies installed; use modest sample |
| N02 | Canonical genuine SQL Server integration in Linux x86-64 CI; Oracle source integration proven separately; offline SQLite is explicitly limited |
| N03 | All critical state changes atomic within canonical DB; rules, assignments, PTP and approvals race-safe; retry jobs safe |
| N04 | Never use customer-provided query code or real PII. Deny by default; encryption in transit/at rest where available; audit security events and data access |
| N05 | Aim at local lightweight p95 API reads <= 500 ms and 95% of 10k-row feed processed <= 2 min (actual environment measured, no claims before tests); full batch reconciliation required |
| N06 | Standard JSON logs, run/trace correlation, redaction, failure signal, queue health, business-date freshness; local UI usable even when cloud unavailable in offline profile |
| N07 | Document recovery, snapshot/restore or reseed, migrations, cost limits, exact demo steps; no production SLA promise |
| N08 | GitHub CI lint/unit, real MSSQL integration, optional Oracle gate + manual perf; no paid deployment prerequisite |
| N09 | Data coverage: seeded smoke fixture, 1k default demo, 10k scale, optional 100k accounts/1M payments in x86 CI or explicit benchmark environment |
| N10 | API versions, schema compatibility, stable source business keys, deterministic job retries, reusable synthetic data |

## Scope priorities
Core delivery: F01–F18, F20. F19 is adapter scaffolding only. P0–P2 offline tests demonstrate behavior but not MSSQL/Oracle capabilities. Business policy and thresholds are **invented assumptions** for the portfolio; never pass them off as Staffconnect's actual policy.
