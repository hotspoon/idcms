# 10 — Verification, synthetic fixtures and portfolio demo

## Test pyramid
- Pure pytest: dates, decimals, DSL validation, scoring, rank, matching policy, DoA and KPI functions (fixed clock).
- API/repository tests: all auth scopes, malformed input, optimistic version/Idempotency-Key, safe errors, consistent transactions; SQLite offline is limited evidence.
- Real SQL Server x86-64 CI: migrations, T-SQL stored procs, filtered uniqueness, lock/concurrent commits, decimal and as-of behavior, role/grant deny, encryption and ledger capability. SQL-only tests must fail or explicitly skip when no genuine server; CI integration gate requires actual execution.
- Oracle protected integration: real fake view SELECT, bound keyset cursor and privilege denial (attempt harmless DML in isolated test schema under read-only account, expect authorization failure; do not target real system); recon snapshot controls. Clearly separate simulated fixture tests.
- Contract: generated OpenAPI and frontend DTOs, source schema (version, headers, hash), rule schema, notification adapter.
- UI: minimal smoke tests for login -> case -> PTP; data ops error review, maker/checker separate users. API auth remains authoritative.
- Performance: bounded fixture with documented run parameters; no load tests on free cloud without user's approval.
 
## Golden fixtures and mandatory tests
Use dates in Asia/Dubai; all IDs fake. Seed clock 2027-01-04 12:00 Dubai unless scenario overrides. Persist exact UTC instant. Examples orient test author, not pre-generated data.

### DPD and score
| Case | Input | Expected |
|---|---|---|
| DPD boundaries | report 2027-01-04; oldest unpaid = same day, 1/30/31/60/61/90/91 days prior; amount > 0 | 0 CURRENT, 1/30 EARLY, 31/60 MID, 61/90 LATE, 91 SEVERE |
| Cure | overdue "0.00", stale date | DPD 0, cure if previously overdue and new verified snapshot |
| Bad date | positive overdue, null or future due date | rejected |
| Score | DPD 45, overdue 6,000, prior broken in previous 30 days | 30+15+15=60 |
| Score cap | DPD 95, overdue 22,000, prior broken | min(100,70+25+15)=100 |

### Rule and assignment
- Maker A cannot approve own draft even with checker permission; checker B can approve exact submission hash; stale If-Match rejected. Activation before date refused. Concurrent overlapping activation cannot create two active versions. Simulation writes no score/assignment state.
- Three open cases queue priority 80,60,60 (ties by DPD then key). Team T has collector A speaks en/ar, required skill LATE, capacity 2/load 1; B speaks en, same skill, capacity 2/load 0; C different team, capacity 10. Case prefers ar -> A only. Next en case continuity B -> B. Third requires nonavailable language -> unassigned and supervisor task. Repeated assignment keeps current eligible assignment; concurrent jobs on two cases for last capacity permit only one net assignment.
 
### Data integration golden batch
- Manifest expects 4 payment rows sum 350.00: +100, +200, +100 identical duplicate of first ID, -50 reversal of +200. 3 unique accepted events, one exact duplicate; committed net 250.00; control net 350.00 including duplicate. Run must apply distinct event amounts, not file total, and show duplicate subtotal. Test replay produces zero additional events.
- Variant different amount or malformed account produces NEEDS_REVIEW, zero publish, no watermark advance. Corrected new manifest/source revision replays whole window; old run immutable. Missing expected row total, malformed amount and non-contiguous sequence all block.
- Oracle keyset ties updated_at and same account different revision, no loss; snapshot consistency and control totals. Crash after stage or commit, then retry; test no duplicate facts. Simulate stale scheduler lease, run completion check after uncertain commit.
 
### PTP cases
Independent accounts; each PTP AED 1,000 activated Dubai 2027-01-01 09:00, due 2027-01-04, cutoff 2027-01-05 00:00 Dubai (= 2027-01-04 20:00Z). Completeness verified through cutoff before finalizing.
| Scenario | Eligible net | Expected |
|---|---:|---|
| 2 eligible payments 400 + 600 | 1000 | KEPT |
| 1 eligible payment 400 | 400 | PARTIALLY_KEPT |
| none | 0 | BROKEN |
| 1000 before cutoff, reversal 500 later | 500 | corrected PARTIALLY_KEPT; preserve KEPT history |
| eligible 1000 arrives after final BROKEN | 1000 | corrected KEPT with recorded revision |
| payment posted effective date strictly after cutoff | 0 | BROKEN + late recovery |
| payment before activation | 0 | no match |
| good payments, incomplete watermark | 1000 | still ACTIVE, due-data-pending |
| two overlapping confirmation requests | n/a | one active only, conflict for second |
| duplicate payment replay | unchanged | idempotent no second match |
| supersede before due after match 400 | n/a | earlier promise terminal, original allocation not reused |
| invalid reversal exceeding original | n/a | reject whole batch |

### DoA and security
- AED 1000.00 supervisor grant valid; AED 1000.01 needs approval officer; AED 10000.00 officer; AED 10000.01 senior grant. Same actor denied even with multiple roles; expired/out-of-scope grant denied. Two concurrent decisions: one terminal; second conflict/stale. Changing snapshot/balance after submit -> stale. Missing auth/token, wrong team, disabled actor, unauthorized read/export, unauthorized audit mutation, injection strings, bad rule operators, secrets redacted. Verify DB permissions against runtime credential, not SA.
 
### KPI fixture (independent period)
| Account | Start baseline | End baseline | End overdue |
|---|---|---|---:|
| A | EARLY | CURRENT | 0 |
| B | EARLY | MID | 200 |
| C | EARLY | EARLY | 150 |
| D | LATE | CURRENT | 0 |
| E | MID | missing | unknown |
Eligible overdue with known end = A–D (4), cured = A,D (2), cure = 50%, one missing end. EARLY denominator 3: current/mid/early each 1/3, count shown. PTP period: 2 KEPT, 1 PARTIALLY_KEPT, 1 BROKEN, 1 due unfinalized, 1 cancelled => kept = 2/4 (50%), pending due=1. With zero denominator return null, not 0%. Repeat as_of cutoff before a correction produces old outcome.

## Performance benchmark plan
Do not claim test targets passed without actual run. Record host/runner CPU, RAM, architecture, OS, DB version, profile, Python version, seed, row counts, commit SHA, cold/warm connection, concurrency and data generation time. Run independent:
1. baseline 1k accounts / 5k payments, functional;
2. 10k accounts / 100k payments, local subset/CI;
3. optional 100k accounts / 1M payment rows, chunked on authorized x86-64 environment.
Measure p50/p95/p99 latency, throughput, error %, peak RSS/VM pressure, batch rows/sec, SQL logical reads and CPU/elapsed, queue/lock wait. Example API p95 target <=500ms for scoped case list warmed at low concurrency, feed target <=2 min for 10k rows in chosen controlled setup. Compare query plan before/after index change; report tradeoffs and cold-cloud latency separately. No performance test against live public services.
 
## 5-minute recruiter demo storyboard
1. Show system diagram and architecture choice; explain M1 + offline vs real SQL Server CI evidence.
2. Data ops: ingest good fixture, then rejected manifest, show reconciliation and successful reviewed replay.
3. Rule maker changes score threshold, another user approves; new effective-date run changes visible explanation. Show no release required.
4. Show deterministic allocation and capacity/language constraints; inspect unassigned reason.
5. Create synthetic PTP, ingest eligible/reversal payments, show status and audit; settlement approval with distinct actor.
6. Finish KPI numerator/denominator, SQL plan and test evidence; state Oracle/ICBS simulation versus real Oracle engine adapter; disclose remaining limits.

## Evidence bundle expected by P6
- README links to diagrams/OpenAPI, actual screenshots or video, synthetic seed and reproducible demo script.
- docs/evidence/ with sanitized test output, DB migration version, T-SQL plans, index before/after benchmark, Oracle SELECT and denied grants, Vault and TDE verification status, audit integrity test, recovery drill and traceability.
- No real banking data, actual secrets, fabricated cloud uptime or fake benchmark. If test fails/blocked, record it and action.

## P1.3a scoped case fixtures

The four-case local smoke fixture has TEAM-A assigned OPEN, TEAM-A unassigned OPEN, TEAM-B assigned OPEN and TEAM-A CURED with ended assignment. Verify collector assignment-only/current membership access, supervisor team reads including cured, auditor masked global access, admin denied, invisible cursor/detail 404, role-header forgery ignored, immediate membership/assignment revocation on subsequent read, decimal-string amounts, filtered unique open/assignment constraints and audit trace correlation. P1.3b separately verifies as-of boundary, no backdating, unique open period, rollback, audit, same-date revised snapshot, duplicate/conflict, historical append without live regression, cure and renewed delinquency. See docs/evidence/p1-history-lifecycle.md. See actual evidence in docs/evidence/p1-cases-read.md.
