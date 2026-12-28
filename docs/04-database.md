# 04 — Database design (logical model and implementation contract)

Canonical storage: Microsoft SQL Server / tested Azure SQL subset. This is the data design; the P1.1 identity subset now has a revisioned migration. AI must create migrations in dependency order and prove them on real SQL Server. Names below are the baseline; make schema changes via documented migrations and update this specification, tests and contracts.

## 4.1 ERD: operational data
```mermaid
erDiagram
    CUSTOMER ||--o{ ACCOUNT : owns
    TEAM ||--o{ ACCOUNT : routes
    ACCOUNT ||--o{ LOAN_SNAPSHOT : has
    ACCOUNT ||--o{ CASE_RECORD : has
    CASE_RECORD ||--o{ CASE_SCORE : scores
    RULE_VERSION ||--o{ CASE_SCORE : explains
    LOAN_SNAPSHOT ||--o{ CASE_SCORE : inputs
    CASE_RECORD ||--o{ ASSIGNMENT : assigned
    APP_USER ||--o{ ASSIGNMENT : handles
    CASE_RECORD ||--o{ CASE_CONTACT : records
    CASE_RECORD ||--o{ PROMISE : promises
    ACCOUNT ||--o{ PAYMENT_EVENT : receives
    PROMISE ||--o{ PAYMENT_MATCH : matches
    PAYMENT_EVENT ||--o{ PAYMENT_MATCH : allocates
    PROMISE ||--o{ PROMISE_STATUS_HISTORY : transitions
    CASE_RECORD ||--o{ COLLECTION_TASK : tasks
    CASE_RECORD ||--o{ APPROVAL_REQUEST : requests
    APPROVAL_REQUEST ||--o{ APPROVAL_DECISION : decisions
    APPROVAL_REQUEST ||--o| SETTLEMENT : approves
    APP_USER ||--o{ APPROVAL_DECISION : decides
```

## 4.2 ERD: authorization, governance and integration
```mermaid
erDiagram
    APP_USER ||--o{ USER_ROLE : granted
    ROLE ||--o{ USER_ROLE : defines
    APP_USER ||--o{ TEAM_MEMBER : member
    TEAM ||--o{ TEAM_MEMBER : groups
    APP_USER ||--o{ COLLECTOR_SKILL : has
    APP_USER ||--o{ COLLECTOR_LANGUAGE : speaks
    APP_USER ||--o{ DELEGATION_GRANT : authorized
    TEAM ||--o{ DELEGATION_GRANT : scopes
    RULE_SET ||--o{ RULE_VERSION : versions
    RULE_VERSION ||--o{ RULE_DECISION : decisions
    FEED ||--o{ JOB_RUN : executes
    FEED ||--|| WATERMARK : checkpoints
    JOB_RUN ||--o{ STAGING_ROW : stages
    JOB_RUN ||--o{ REJECT_RECORD : rejects
    JOB_RUN ||--o{ RECON_RESULT : reconciles
    REJECT_RECORD ||--o{ REJECT_ACTION : remediates
    JOB_RUN ||--o{ LOAN_SNAPSHOT : publishes
    JOB_RUN ||--o{ PAYMENT_EVENT : publishes
    AUDIT_EVENT }o..|| ACTOR_REF : attributed
    OUTBOX_EVENT ||--o{ DELIVERY_ATTEMPT : sends
```
Job_run is used for feed and domain runs. For graph readability only feed jobs are linked to FEED; actual job_run.feed_id nullable for domain jobs. ACTOR_REF is a conceptual reference, resolved to service identity or user; audit must retain actor identifiers even after deactivation.

## 4.3 Data dictionary
Conventions: internal PK id UUID/uniqueidentifier, FK same type, created_at/updated_at datetime2(6) UTC unless otherwise stated, row_version bigint optimistic version incremented on writes (can map to separate SQL Server rowversion if API chooses binary ETag). External IDs NVARCHAR bounded (typically 64); enums CHECK constraints + app enum; dates DATE; money DECIMAL(19,2); strings bounded and sanitized. All required FK columns NOT NULL except explicitly optional. JSON NVARCHAR(MAX) with ISJSON checks on canonical DB; validate structure in app. Do not equate SQL Server rowversion with timestamp.

### Identity and case management
| Table | Key data, invariant |
|---|---|
| app_user | id, external_subject unique, username unique, password_hash nullable for OIDC, enabled, capacity int >=0, row_version |
| role | id, code unique; predefined role codes (COLLECTOR, TEAM_SUPERVISOR, RULE_MAKER, RULE_CHECKER, APPROVAL_OFFICER, DATA_OPERATOR, AUDITOR, PLATFORM_ADMIN) |
| user_role | user_id, role_id composite unique; changes audited |
| auth_session | id, user_id, unique access/refresh token digests, issued_at, access/refresh expiry, revoked_at, row_version; rotate both hashes with CAS; no raw tokens |
| team | id, code unique, enabled |
| team_member | team_id, user_id composite unique, enabled |
| collector_skill | user_id, skill_code composite unique |
| collector_language | user_id, language_code composite unique |
| delegation_grant | approver_id, team_id, tier, min_amount, max_amount nullable (unbounded), valid_from/to UTC, enabled; amount bounds and valid interval checks |
| customer | source_system, external_customer_id unique composite, display_name, preferred_language, synthetic_identifier_ciphertext nullable, ciphertext_key_version nullable, current record and version |
| customer_history | customer_id, valid_from_utc, valid_to_utc nullable, field snapshot (display initial and language), change_run_id; append new + close previous in same transaction |
| account_history | account_id, valid_from_utc, valid_to_utc, customer_id, team_id, product, currency, status, change_run_id |
| team_member_history | team_id, user_id, valid_from_utc, valid_to_utc, enabled, change_run_id |
| account | customer_id, team_id, source_system, external_account_id unique composite, product_code, currency='AED', status, row_version |
| loan_snapshot | account_id, report_date, source_revision, oldest_unpaid_due_date nullable, overdue_amount >=0, outstanding_amount >=0, dpd >=0, source_run_id, received_at, payload_hash; unique(account_id,report_date,source_revision); append only |
| case_record | account_id, opened_at, closed_at nullable, status OPEN/CURED, row_version; filtered unique active per account; derived current case summary references latest verified snapshot |
| case_score | case_id, report_date, snapshot_id, rule_version_id, priority_score 0..100, bucket, strategy_code, factors_json; unique(case_id,snapshot_id,rule_version_id); immutable |
| assignment | case_id, collector_id, assigned_at, ended_at nullable, rule_version_id nullable for manual, reason, actor, decision_run_id nullable; unique active per case |
| case_contact | case_id, actor_id, channel enum, result enum, short synthetic note, occurred_at; immutable facts |
| collection_task | case_id nullable, promise_id nullable, kind, team_id nullable, owner_id nullable, due_at, state, dedup_key unique, reason, row_version |

### Rules, PTP and approvals
| Table | Key data, invariant |
|---|---|
| rule_set | code unique, current pointer nullable, row_version; lock row for activation |
| rule_version | ruleset_id, version_no, schema_version, payload_json, payload_hash, state, maker_id, submitted_by nullable, effective_from_date, effective_to_date nullable, approved_at nullable, row_version; unique(ruleset_id,version_no); unique approved activation date via dedicated lock and constraints |
| rule_decision | version_id, checker_id, action, payload_hash, reason, decided_at; append-only |
| promise | case_id, account_id, amount >0, currency AED, due_date, made_at, activated_at nullable, ended_at nullable, status, supersedes_id nullable, row_version; composite FK or invariant ties case/account; filtered unique ACTIVE account; amount validated against snapshot at confirm |
| payment_event | account_id, source_system, external_payment_id, effective_at, effective_date, amount_signed !=0, currency AED, event_type POST/REVERSAL, reverses_event_id nullable, source_run_id, payload_hash; composite unique(source_system,external_payment_id); immutable |
| payment_match | payment_event_id, promise_id, signed_amount, effective_at, origin_match_id nullable for reversal, matched_at; unique(payment_event_id,promise_id); immutable signed allocations |
| promise_status_history | promise_id, previous_status nullable, new_status, net_paid, effective_at, recorded_at, source_run_id nullable, revision; unique(promise_id,revision); immutable |
| approval_request | case_id, requester_id, type, payload_json, hash, snapshot_id, requested_amount, state, submitted_at nullable, row_version |
| approval_decision | request_id, approver_id, grant_id, decision, decided_at, payload_hash, reason; one terminal decision per request; immutable |
| settlement | request_id unique, case_id, approved_concession, approved_terms_json, approved_at; simulated record only |
| idempotency_record | actor_ref, operation, idempotency_key, request_hash, response_status, response_ref/body redacted, expiry_at; composite unique actor/operation/key; same key diff payload => conflict |

### Data platform and audit
| Table | Key data, invariant |
|---|---|
| feed | code unique, contract_version, enabled, schedule_code, source adapter type |
| job_run | job_code, feed_id nullable, run_key unique, business_date, state, attempt_count, parent_run_id nullable, window_start/end, fingerprint nullable, heartbeat_at, planned/start/end timestamps, counts, error_code, row_version |
| watermark | feed_id unique, last_success_key, watermark_type, watermark_value, last_run_id, row_version; only advance in reconciled publish transaction |
| staging_row | run_id, ordinal, source_key nullable, canonical_payload_json (synthetic only), payload_hash, validation_state; unique(run_id,ordinal) |
| reject_record | run_id, ordinal, source_key nullable, masked_payload_reference, code, reason, state OPEN/RESOLVED, resolved_by nullable; unique(run_id,ordinal,code) |
| reject_action | reject_id, actor_ref, action, reason, new_input_ref nullable, replay_run_id nullable, recorded_at; immutable |
| recon_result | run_id unique, expected_count/totals, observed_count/totals, accepted/rejected/duplicate counts and totals, status, manifest_hash, computed_at, details JSON |
| audit_event | id, occurred_at, actor_type/id, action, entity_type/id, outcome, trace_id, run_id nullable, masked_before/after JSON, reason, schema_version, hash metadata if enabled; append-only, no cascade deletes |
| outbox_event | id, event_type, dedup_key unique, entity_ref, safe_payload_json, created_at, next_attempt_at, status, attempt_count, delivered_at nullable, row_version |
| delivery_attempt | outbox_id, attempt_no, attempted_at, result_code, safe_error, unique(outbox_id,attempt_no); immutable |

## P1.1 implemented identity subset

Alembic revision `0001_identity` creates app_user, role, user_role, team and team_member with UUIDs, bounded Unicode fields, UTC timestamp representation, unique identities, composite membership keys, foreign keys without cascade, capacity/version checks, and a user lookup index on team_member. Model metadata and migration are tested together in disposable SQLite. SQL Server DDL preview uses UNIQUEIDENTIFIER, NVARCHAR and DATETIME2(6); no real SQL Server execution yet. SQLite's text collation, type enforcement and concurrency are not canonical.

The revision is forward-only to avoid destructive downgrade; use an approved recovery snapshot if needed. P1.2 adds revision 0002_session (auth_session and audit_event), with explicit synthetic seed CLI and audited initial grants. Session rotation/revocation and auth audit share transactions. P1.2 does not implement arbitrary role mutations or effective periods. Identity history and team membership effective periods are deferred to the P1.3 policy review/implementation slice.

## P1.3a implemented case read subset

Revision `0003_cases` creates customer, account, loan_snapshot, case_record, and assignment. It stores a composite account/snapshot FK, AED Decimal amounts, case state/closed_at consistency, active case and assignment filtered unique indexes for SQLite and MSSQL preview, and bounded fields. Snapshot source_run_id is deterministic fixture provenance (FK to the future P2 job registry not implemented); case snapshot pointer is explicitly selected by the fixture, not an ingestion publisher. Rule/decision assignment provenance, contact, score and actual source integrations remain later work. Migration is forward-only and additive.

## 4.4 History and invariants

Confirmed policy: customer/account/team membership effective periods use half-open UTC intervals. Close prior and append next atomically, no backdating in P1.3; legacy memberships have no invented pre-migration history. P1.3b implements history services and as-of queries; no historical authority may expand present scope. Revision 0004_history creates the three history tables, filtered unique open rows and interval checks. Legacy records receive a migration-time baseline; new fixtures receive a seed-time baseline. Customer/account changes use optimistic version CAS; membership changes use the expected open-period start and CAS closure. Current record, closed/open history and masked audit are written in the same caller-owned transaction. No backdated writes; the caller must roll back on conflicts. Account association/currency/source keys remain immutable in P1.3. Changes of team routing or membership revoke case access immediately on the next read; assignment eligibility reconciliation stays P3.

- Valid intervals are half-open [start,end), end null means open. Close old and append new using transaction/lock; filtered unique open row where possible. Rule dates use DATE, customer history and assignment intervals use UTC timestamps.
- Loan snapshots append revised report-date rows (source_revision monotonic per key), never overwrite old snapshots. As-of reporting chooses highest published revision with received_at <= requested cutoff, then appropriate report_date. Reject equal external revision with different payload. Never select a future report.
- A payment event is never updated/deleted; source corrections produce a distinct reversal plus replacement posting. Cumulative reversed amount <= original signed positive posting; no reversal of reversal in v1.
- Every business state change writes audit in the same database transaction, even if using stored procedure; events requiring outbound delivery also write outbox when that component is implemented (P4/P5). Effective history answers *what was valid when*; audit answers *who changed what and why*.
- SQL constraints and service validation both needed; test actual SQL Server filtered indexes, isolation and grants. Avoid cascade deletes of facts/audit. Deactivate users/cases rather than deleting historical records.

## 4.5 Suggested filtered indexes / query tuning
Implement SQL Server dialect migrations (SQLite equivalents may be approximate).
| Index | Key/include/predicate | Main query |
|---|---|---|
| UX_account_source | source_system, external_account_id | Idempotent source mapping |
| UX_snapshot_key | account_id, report_date, source_revision unique | Append/replay |
| IX_snapshot_asof | account_id, report_date DESC, source_revision DESC INCLUDE(received_at,dpd,overdue_amount) | Latest report |
| UX_case_open | account_id WHERE closed_at IS NULL unique | One open case |
| UX_assignment_active | case_id WHERE ended_at IS NULL unique | Assignment uniqueness |
| IX_assignment_load | collector_id, ended_at INCLUDE(case_id) | Capacity |
| IX_score_queue | report_date, bucket, priority_score DESC, case_id | Work queue |
| UX_promise_active | account_id WHERE status='ACTIVE' unique | Single active promise |
| IX_promise_due | status, due_date INCLUDE(account_id,amount) | Finalization |
| UX_payment_source | source_system, external_payment_id unique | Payment replay |
| IX_payment_match | account_id, effective_at INCLUDE(amount_signed,event_type) | Match window |
| IX_history_asof | promise_id, recorded_at DESC, revision DESC | Classification as of time |
| IX_approval_queue | state, submitted_at, case_id | Review queue |
| IX_job_monitor | job_code, business_date, state, heartbeat_at | SLA/health |
| IX_reject_queue | state, run_id, code | Remediation |
| IX_audit_entity | entity_type, entity_id, occurred_at DESC | Timeline |
| IX_outbox_pending | status, next_attempt_at | Dispatch |

Measure query plan with representative data and SET STATISTICS IO/TIME in nonproduction SQL Server. Capture actual execution plan, logical reads, elapsed time, row estimation, before/after; avoid blind indexes and use parameterized queries. Keep benchmark fixture and exact versions. Do not report invented speedup.
 
## 4.6 Stored procedures and views deliverables
At least two meaningful T-SQL procedures (not wrappers around arbitrary SQL):
- dbo.usp_case_queue: team, business_date, cursor, page_size, optional supported filters; result only matching authorized scope resolved by service. Non-dynamic parameterized T-SQL, stable sorting; stored procedure is not a substitute for API authorization.
- dbo.usp_ptp_due_candidates: as_of cutoff and watermark completeness; returns bounded eligible active/finalized-correction candidates; service owns transactional matching/classification invariants.
Optional reconciliation aggregate procedure if measured useful. Test parameter validation, paging, empty sets, plan and privileges. Use explicit column names; do not SELECT * from raw PII roles.
- rpt.v_case_snapshot_daily: PII-free dated data including snapshot IDs.
- rpt.v_bucket_transitions: approved fixed baseline taxonomy.
- rpt.v_ptp_outcomes: masked promise IDs, due date, classification revision.
- rpt.v_payment_net_daily and rpt.v_job_quality: signed amounts, counts and freshness, no raw payload.
Reporting roles SELECT only authorized views; Power BI connection optional.
 
## 4.7 Dialect / encryption caveats
SQL Server-specific features (filtered indexes, stored procs, lock hints, TDE, ledger/permissions) tested on supported infrastructure. Azure SQL is a different service; confirm feature support and licensing separately. SQLite is intentionally not evidence for them. For column-level encryption, implement application AES-GCM envelope encryption using a maintained library + key version, random nonce, record/field AAD; key from Vault. Optionally evaluate Always Encrypted only with compatible client and separate test. Follow docs/07 for audit ledger/digest and TDE verification; no production-grade/compliance claim without actual validation.


## P2.2 staging foundation

Revision `0005_staging` adds job_run, staging_row, reject_record and recon_result for file preflight only. Job runs identify feed/source/sequence by code until the full feed/watermark registry is introduced. Run key is the canonical manifest hash; fingerprint is the verified file hash. A filtered unique pending-window index, unique run key and unique run/ordinal protect staged identity; this is not a worker lease or publication fence. JSON payload fields use NVARCHAR(MAX) and ISJSON checks for MSSQL, text offline. Controls use DECIMAL(38,2) on MSSQL and exact decimal text with a typed adapter on SQLite to avoid aggregate precision loss. Existing P1 business tables are unchanged. Revision is forward-only; disposable migration and metadata checks passed, real SQL Server execution pending.
