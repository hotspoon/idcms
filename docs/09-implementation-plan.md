# 09 — Milestones, execution plan and acceptance gates

Build a single repository through thin vertical slices. Do not implement all components at once. Suggested duration 6–10 weeks part-time, depending on learning, cloud account availability and verification. The timeline is an estimate, not a deadline or guarantee.

```mermaid
flowchart LR
    P0["P0 Foundation"] --> P1["P1 Identity + DB"]
    P1 --> P2["P2 Feed pipeline"]
    P2 --> P3["P3 Rules + allocation"]
    P3 --> P4["P4 PTP + approval"]
    P4 --> P5["P5 Security + jobs + KPI"]
    P5 --> P6["P6 Evidence + demo"]
```

## Roadmap at a glance (seven phases)

Build one working product incrementally. Each phase adds a demonstrable outcome to the previous one.

| Phase | Focus | Demonstrable outcome | Primary specs |
|---|---|---|---|
| P0 | Foundation | Backend and web shell start locally; health checks and tests work | 02, 06, 07, 08 |
| P1 | Identity, database, cases | Sign in as distinct users and view only authorized synthetic cases | 01, 03, 04, 06, 07 |
| P2 | Data engineering | Import a valid feed, reject a bad batch, replay corrected input and inspect reconciliation | 04, 05, 06, 10 |
| P3 | Rules and allocation | Independently approve a rule version, score accounts and allocate eligible collectors | 03, 04, 06, 10 |
| P4 | Collection workflows | Record promises, ingest payments, classify outcomes and approve a simulated settlement | 03, 04, 06, 10 |
| P5 | Security, jobs and analytics | Run scheduled jobs, inspect audit and dashboard KPIs, verify DB security and query tuning | 04, 05, 06, 07, 08, 10 |
| P6 | Portfolio release | Reproduce an end-to-end demo and inspect actual integration and benchmark evidence | 07, 08, 10, 11 |

Document numbers refer to files in docs/. No additional project or architecture change is required.

## Incremental working agreement

- Read AGENTS.md, PROJECT_STATUS.md and the specifications for the active phase before editing. Start with the smallest useful slice.
- Each slice includes applicable tests and a short local demo or verification command. Build UI alongside its backend workflow, not a separate full UI project.
- Update PROJECT_STATUS.md after each slice: requirement IDs, changed files, command results, risks and next task. Update README.md run instructions when runnable commands change; update only the affected spec, contract and tests when a decision is clarified. Record accepted architecture changes in docs/adr/.
- Default to native ARM64, SQLite offline and deterministic fixtures. Do not start containers or sign up for cloud services in P0.
- Keep implementation evidence separate from integration evidence. Record NOT_RUN or BLOCKED when a required real database test cannot run; never treat SQLite or fixture tests as a substitute. Independent offline work may continue with explicit status and user approval, without marking the blocked phase passed. Oracle cloud execution is opt-in; real Oracle evidence is still required for F03.
- Stop at the phase gate, report actual results and request approval before the next major phase. No automatic commit, push, provision or deployment.

## Clarifications to resolve when needed

These are review checkpoints, not additional features, implementation phases or new business policies. Preserve the existing requirements. If policy is ambiguous, resolve with the user before implementing the affected behavior.

| Review checkpoint | Phase | Update existing specification(s) |
|---|---|---|
| Collection case lifecycle and effects on assignments/tasks/PTP | P1 / P4 | 03, 04, 10 |
| Endpoint permissions and object/team scope | P1, then each protected endpoint | 01, 06, 07, 10 |
| Effective-dated customer/account/team history | P1 | 04, 10 |
| Cross-feed readiness and stale/partial snapshot behavior | P2 | 02, 05, 10 |
| Formal feed contracts and validation tests | P2 | 05, contracts/, 10 |
| Lease ownership and stale-worker publish prevention | P2 / P5 | 05, 07, 10 |
| Late-arriving payment ordering, capped matches and reversals | P4 | 03, 04, 10 |
| Acceptance-gate consistency and actual evidence | Every phase | 09, PROJECT_STATUS.md |
| Minimal consistent UI, loading/empty/error states | P0 onward, per screen | 06 |

## Milestones and gates

### P0 — Repository and environment (2–3 focused sessions)
Requirements N01(part), N06(part), N07(part), N08(part), N10(part). No functional business requirements are completed in P0.
Tasks (execute in order):
1. Inspect local toolchain, runtime and repository; select and smoke-test Python/Node versions and a single lock strategy per ecosystem.
2. Set up the minimal backend: FastAPI app, validated settings, explicit offline profile, liveness/readiness and first tests.
3. Set up the minimal React/TypeScript/Vite shell, API connectivity and lint/type checks.
4. Add ignore rules, placeholder-only .env.example, documented Makefile setup/dev/test targets and CI unit workflow. Keep PROJECT_STATUS.md current.

Planned verification: locked dependency install, backend pytest and Ruff checks, frontend lint/typecheck/build, HTTP health smoke tests and secret review. Record exact commands once implemented. No customer models, auth, ETL, cloud or container startup in P0.
Gate: clean checkout documented install (or commands proven in actual env); app liveness, test skeleton, lint/type checks pass, no committed secrets; no fake business routes. Record observed platform/runtime.
 
### P1 — Identity, SQL schema and cases (week 1–2)
Requirements F01,F02,F13(part),F14(part),N02,N03. Implement roles/scope, seeded users/teams, auth/session, protected case list and detail; Alembic first migrations, customer/account/loan/case models, history and append-only audit abstraction. Build x86-64 CI SQL Server service and run migrations, seed and auth tests. Basic UI login, work queue.
P1 incremental slices:
- P1.1 — identity schema, explicit offline store, revisioned migration and constraint tests.
- P1.2 — local seeded identity, secure session lifecycle and login/me UI; decide the session approach per 07 before implementation.
- P1.3 — customer/account/team effective history and collection-case scope/read UI, extend the P1.2 audit abstraction; policy confirmed. P1.3a implements read schema, scoped queue/detail and fixture; P1.3b implements history/as-of and verified-snapshot lifecycle transitions. Local implementation gate passed.
- P1.4 — manual real SQL Server x86-64 CI workflow and integration suite passed (user-confirmed on 2026-12-27, after BIT equality fix; see [P1.4 evidence](evidence/p1-mssql-integration.md)).

Gate: real SQL Server migration and rollback or documented forward-only check; cross-scope/expired/index constraints tests; SQLite functional tests separately. Cloud config optional and not mandatory. No P1 completion if real MSSQL integration unavailable; record blocked gate and continue unrelated offline development with explicit status.
 
### P2 — Data engineering (week 2–3)
F03–F05,F16,N03,N06. File contracts, fixtures, simulated Oracle owner views/read-only reader, source adapters, manifest/hash/watermark/staging/recon/reject/replay/run registry, CLI job runner, data ops screen. Real Oracle integration in protected opt-in environment.
P2 incremental slices:
- P2.1 — typed v1 file/Oracle fixture contracts, generated JSON schemas, bounded file preflight and hashed synthetic examples (local tests passed).
- P2.2 — durable job run, staging/reject and source-control result, replay linkage, audit and rollback in 0005_staging (local tests passed; real MSSQL NOT_RUN).
- P2.3 — verified business/reference/duplicate reconciliation, real publication, contiguous checkpoints, cross-feed readiness and durable lease/fencing.
- P2.4 — data-operator API/UI, job orchestration and reviewed replay/alerts.
- P2.5 — actual Oracle read-only views/grants and MSSQL publication/locking integration.

Gate: valid batch, duplicate no-op, mismatched control, invalid record, corrected replay, late source and failed publish; contiguous watermark and no partial data visibility. Verify actual Oracle SELECT/read-only grants and query binds; if unavailable, mark F03 and the required P2 integration gate BLOCKED and test fixtures separately. Do not mark P2 passed solely on fixture evidence.
 
### P3 — Configurable rules and auto allocation (week 3–4)
F06–F09,F07. Typed DSL, initial seed policy, version approval and activation, historical effective period, preview/explain, DPD and score, auto allocation, concurrency tests. UI guided rule form + allocation preview.
Gate: bucket boundaries, active version date, self-approval and stale hash denied, overlap race prevented, deterministic scoring/assignment, one active assignment, capacity never exceeded on real MSSQL simultaneous writes (with separate sessions).
 
### P4 — Promise to pay, settlement and delegated workflow (week 4–6)
F10–F12,F20. PTP lifecycle and matching, reversal/late input, completeness gating, settlement request/approval and DoA, task/reminder/escalation. UI case timeline and approval inbox.
Gate: signed net matching, no double promise or payment match, partial/kept/broken scenarios, reversal/correction, due cutoff and late-posting tests, self-approval denied, exact amount thresholds and concurrent decision tests on MSSQL, no actual financial operation.
 
### P5 — Hardening, scheduler, security and analytics (week 6–7)
F13–F19,N04,N06. Implement actual T-SQL procedures and tuning, SQL Server permissions, TDE verification, column crypto, audit ledger/digest path with independent verifier, Vault integration, optional Redis/Celery adapter, outbox mock sink, KPI views/reports, failure/alert diagnostics. Preserve CLI offline.
Gate: real DB procedure/index/permission/locking proof; TDE capability evidence or transparent blocked item, crypto and rotation/tamper tests, independent audit digest verification where supported, no secret leakage, scheduler restart and outbox duplicate tests. Golden KPI fixture matches hand calculation. Adapter-only SMS/email/document mocked.
 
### P6 — Portfolio release (week 8+)
All IDs and acceptance evidence. Run integration and regression suite, capture plans/benchmarks, runbook, migration and recovery drill, OpenAPI, screenshots or video, demo seed/script, diagrams, README and requirement evidence map. Optional approved cloud demo only.
Gate: offline demo reproducible by reviewer; genuine SQL Server/Oracle evidence with version and test logs; results actually measured; unsupported items clearly marked, no deployment/compliance/availability claim without proof. Run case review using START-HERE prompt.

## Traceability matrix (planned evidence, not results)
| Job vacancy requirement | ID | Milestone | Evidence to collect |
|---|---|---|---|
| Python secure REST auth | F01 | P1 | Scoped route tests, OpenAPI |
| Core case data/domain | F02 | P1 | Seed, API walkthrough |
| Oracle read-only ICBS ILREP + customer | F03 | P2 | Real Oracle view/grant logs |
| AFS/payment feeds | F04 | P2 | Contract tests, files, reversal events |
| Extract/load/recon/reject/alerts | F05 | P2/P5 | Batch runs and replay logs |
| Configurable no-release rules | F06 | P3 | DSL + UI config version |
| Maker-checker/versioning | F07 | P3 | Distinct checker and stale tests |
| Segmentation/priority | F08 | P3 | DPD table, explanation |
| Capacity/skill/language/continuity | F09 | P3 | Determinism, concurrency |
| PTP matching/classifications | F10 | P4 | Golden PTP tests |
| Reminders/escalation/alarms | F11 | P4/P5 | Task and outbox dedup |
| Delegation of authority | F12 | P4 | Tier and race tests |
| Effective-dated history/audit | F13 | P1/P5 | As-of queries + append-only integrity |
| MSSQL schema/index/stored proc/query tuning | F14 | P1/P5 | CI, plan and measurements |
| TDE and column encryption | F15 | P5 | Config verification + crypto tests |
| REST/file interface, scheduling monitor | F16 | P2/P5 | API, scheduler, job dashboard |
| Vault and service accounts | F17 | P5 | Tested Vault, least privilege |
| Power BI/KPI cure, roll, PTP kept | F18 | P5 | SQL views, validated denominator |
| Future SMS/email/doc management | F19 | P5 | Safe interface mocks |
| Collection strategies/settlements | F20 | P3/P4 | Version mapping, approved simulated terms |

## PROJECT_STATUS.md format
```markdown
# Project status
Current phase: P0
Status: NOT_STARTED
## Requirement evidence
| Requirement | Status | Commit/test/artifact | Notes |
|---|---|---|---|
| F01 | NOT_STARTED | - | - |
## Current slice and decisions
## Tests actually run (command, environment, exit code)
## Blockers and limitations
## Next milestone
```
Status vocabulary NOT_STARTED/IN_PROGRESS/PASSED/BLOCKED/NOT_RUN/DEFERRED. A phase is PASSED only when its required gates pass; optional tasks can be recorded as DEFERRED and do not waive required evidence. Record date and actual environment. Planned gates must never be recorded as PASSED until verified.
