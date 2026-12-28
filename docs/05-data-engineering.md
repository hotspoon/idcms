# 05 — Data engineering and integration design

## 5.1 Source boundaries
We have no real bank schema/access. ICBS (including ILREP) and AFS names are conceptual source systems from the vacancy; the following columns and views are fictional portfolio contracts. Use read-only Oracle service identity for ICBS. Real Oracle integration test verifies actual SELECTs and failed DML, not access to an actual bank.

| Source/feed | Interface and grain | Unique business key | Cursor |
|---|---|---|---|
| ICBS_CUSTOMER | Oracle demo view DEMO.V_CUSTOMER_RO, one customer revision | external_customer_id + source_revision | (updated_at, external_customer_id, source_revision) |
| ICBS_ILREP | Oracle demo view DEMO.V_ILREP_RO, dated loan revision | account_id + report_date + source_revision | (updated_at, account_id, report_date, source_revision) |
| AFS_ACCOUNTS | CSV account master/mapping revision | external_account_id + source_revision | manifest sequence |
| PAYMENT_POSTINGS | CSV immutable POST/REVERSAL event | source_system + external_payment_id | manifest sequence and complete_through UTC timestamp |

Oracle setup script creates fake owner tables/views in isolated demo schema and separate reader with SELECT on those two views only. No DML or direct base-table privileges for reader. Use python-oracledb binding and explicit columns; verify TLS connection/wallet requirements. Use consistent high-water boundary captured at start and lexicographic ordered keyset pagination. Late updated rows get new source revision; source emulator must regenerate monotonically updated timestamps, test overlap re-read. For Oracle extraction use stable source snapshot/consistent read or source-provided closed control counts; if impossible mark source incomplete, do not claim reconciled.

AFS establishes account mapping, product/team route. ICBS authoritative for customer and loan snapshot values; AFS must reference known customer; conflicting mapping rejects; account external keys normalized across both by mapping. Run ICBS_CUSTOMER then AFS_ACCOUNTS then ILREP so dependencies exist. If real ICBS-like source emits account without AFS mapping, reject and replay. Payments reference canonical external account key; source payment can never create an account.

## 5.2 Manifest / field contract
Each file accompanied by manifest JSON with schema_version, feed_code, business_date, source_system, sequence_no, file_name, content_sha256, expected_row_count, expected_signed_amount_aed for payments else null, complete_through_utc for payment feed, produced_at_utc. Use strict CSV UTF-8, header schema, ISO dates, quoted strings, decimal strings, max file 25 MB for demo, no path traversal or arbitrary remote file paths. Filename sanitized, bytes hash verified, manifest supplied separately before reading. No real data; store raw file only outside git. Contract examples in contracts/feed-examples.json are row/manifest field illustrations, not actual CSV or computed hash.

Oracle expected counts must come from same closed snapshot/control metadata; expected totals for ILREP sum overdue amount, AFS/customer row count only. Treat missing controls as failure. Record extract window start/end and snapshot reference.

## 5.3 Pipeline flow
```mermaid
flowchart TD
    T["Schedule/manual trigger"] --> K["Compute run key and acquire lease"]
    K --> R{"Prior committed run?"}
    R -->|Yes| D["Return prior result"]
    R -->|No| E["Capture source bounds + controls"]
    E --> S["Stream rows in bounded chunks to staging"]
    S --> V["Schema / type / reference / biz validation"]
    V --> B{"Valid and not duplicate?"}
    B -->|Invalid| Q["Reject record + reason"]
    B -->|Duplicate| U["Identical duplicate classify; conflict reject"]
    B -->|Valid| A["Stage candidate facts"]
    Q --> C["Reconcile counts and totals"]
    U --> C
    A --> C
    C --> G{"Complete, controls equal, no unresolved rejects?"}
    G -->|No| F["FAILED or NEEDS_REVIEW; HOLD publish + watermark"]
    F --> N["Dedup alert and reviewed replay"]
    N --> T
    G -->|Yes| P["Atomic publish facts + audit + checkpoint"]
    P --> H["SUCCESS; domain jobs unlocked"]
```

### Validation and reconciliation
- Strict types, non-null IDs, unique key/revision, customer/account references, date/money/currency rules, source revision monotonic, reversal references and cumulative amount. No accepting NaN, infinities, negative overdue, invalid dates, unsafe formula cells on exports, unreasonable row sizes.
- Distinguish expected identical source replay (same business key/hash) from contradictory duplicate. Exact replay may be a duplicate no-op, counted and tracked; conflicting duplicate rejected. Duplicate payment ID with different amount must never overwrite immutable fact.
- Control counts: source_rows = accepted_new + identical_duplicate + rejected_rows (count distinct rejected ordinals, not reasons). File manifest counts all data rows. For payments, source signed sum equals sum of candidate/new + replayed duplicate + rejected rows with parseable amount. If any amount invalid, totals reconciliation fails; never coerce unknown amount to zero. Reversals signed negative. Additionally check committed new-row count/total equals candidate expected change accounting for exact duplicates. For ILREP reconcile sum of overdue similarly; check balance consistency overdue <= outstanding. Report source control hash, stage counts, publish counts, totals and reasons.
- Strict v1 publish policy: ANY unresolved rejected record/control mismatch blocks entire run publish and watermark advance; accepted candidates retained staging only. Identical duplicates without conflict permitted. Corrected inputs are a new reviewed replay linked to original run; original input remains untouched. Do not drop a bad row, mark a reject resolved without correction, or silently advance watermark. For corrections, require new source revision/manifest that explicitly supersedes failed attempt, revalidate whole window.
- Page/chunk size 250–500; stream CSV and Oracle rows, no loading entire data set into pandas memory. Stage in chunks; validate in bounded queries with no N+1. Publish one transaction for demo-sized verified window, or document a future shadow batch/publish marker approach for huge loads. No partially published window visible to consumers.
- Recheck unique keys and controls under transaction at publish; update same-feed watermark with compare-and-swap lock. Only one active run per feed/window; lease and DB uniqueness, not Redis alone. Source feeds are never written back.

## 5.4 Job state and reliability
```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> VALIDATING
    VALIDATING --> RECONCILING
    RECONCILING --> PUBLISHING
    PUBLISHING --> SUCCESS
    RUNNING --> RETRY_WAIT: transient
    VALIDATING --> NEEDS_REVIEW: bad data
    RECONCILING --> NEEDS_REVIEW: mismatch
    PUBLISHING --> RETRY_WAIT: transient
    RETRY_WAIT --> RUNNING
    RETRY_WAIT --> FAILED: attempts exhausted
    RUNNING --> FAILED: permanent
    NEEDS_REVIEW --> [*]
    FAILED --> [*]
    SUCCESS --> [*]
```
Recover stale heartbeat under lease after expiry; same run_key reuses attempt state or cleans incomplete staging. If uncertain commit, inspect published run/dedup keys before retry. Use run_key hash of job_code/feed_code + window identity/source snapshot/version + contract version (+ scope if domain). New corrected source fingerprint uses new run_key but same window replay linkage. Reject action audited, no source mutation. Run metadata persisted (time, row counts, signed totals, errors, attempts, correlation ID). Retry transient errors capped at 3 attempts with jitter; permanent schema/data errors require review. Retry DB deadlock or temporary network issue only when idempotent and deadline bounded.

### Scheduled plan — Dubai business timezone
Illustrative; choose explicit cron/CLI schedules only once user enables jobs; no running cron changes here.
| Job | Target schedule | Dependency |
|---|---|---|
| ICBS customers / AFS / ILREP | 02:00 daily chain C -> AFS -> ILREP | Report date previous business day, complete controls |
| Payments | 03:00 daily + optional manual/intraday | Accounts exist, manifests sequence contiguous |
| Score/allocate | After successful snapshot chain and required payment run | Active effective version |
| PTP matching | On each reconciled payment batch | Accepted postings; handles late/reversal |
| Due finalization and reminders | 05:00 daily | completeness through due cutoff for finalization |
| Outbox | CLI once per demo; optional beat every 5 min | Pending messages |
| KPI refresh | after daily chain | Published source/run IDs |

Manually pass business_date in demo; if machine sleeps scheduler does not magically run. Catch-up uses explicit missing business-date windows ordered oldest first; alert stale sources. Polling can keep Azure awake, so default hybrid uses manual/on-demand runs with short-lived connections, not always-on loops. Do not finalize PTP when feed incomplete. Completeness watermark is source assertion with contiguous sequence; prevent retroactive false assertion by reporting late corrections.

## 5.5 Feed contracts and diagnostics
- Define typed DTOs/JSON schema and CSV import templates, schema version compatibility tests. Source fixtures generated deterministically (seed 42 by default), no external sourced personal data.
- Alert severity: ERROR failed/mismatch, WARN stale/late correction, INFO success summary. Masked reject reasons and hashes, authorized replay, source run/ordinal.
- Metrics: feed duration, staged/accepted/rejected/dupe counts, signed totals, retry count, watermark lag, pending outbox and oldest age. Limit metric labels to feed/state, no per-customer IDs.
- Source run dashboard lists planned/start/end, attempt #, status, expected vs observed totals, reject count, replay lineage. Operators can review and trigger a scoped replay; never edit published payments.


## Implemented P2.1–P2.2 subset (2026-12-28)

- FileManifest is v1, AFS/payment only. Input JSON is bounded at 16 KiB, rejects duplicate fields, and uses flat safe CSV basenames, lowercase SHA-256, integer sequence/count, strict ISO UTC/date and decimal strings. The 25 MiB file snapshot is hashed before parsing, spooled to temporary storage above 1 MiB and streamed from the same bytes. Strict ordered headers are the DTO field order. Payment CSV empty reversal reference corresponds to null. Amounts are DECIMAL(19,2) row values and control aggregates may use DECIMAL(38,2).
- Typed customer and ILREP fixture rows enforce dates, revision, AED, due-date and balance invariants; no actual Oracle connection, query or control snapshot exists yet.
- Preflight accounts for format-valid/rejected ordinals and all parseable signed amounts; unknown/partial totals are null. Repeated rows count in source totals. The CLI is read-only and returns a nonzero exit on failure; a passing preflight is not final reconciliation.
- 0005_staging stores immutable input fingerprint and canonical manifest, validated candidates in 250-row batches, masked ordinal/error rejects and source controls in a caller-owned transaction. The pending run is RECONCILING, bad data NEEDS_REVIEW. Incorrect file hash/name/size is refused and leaves no committed run. Exact manifest replay rechecks bytes and returns the prior run; a reviewed correction must link a failed run in the same feed/source/date/sequence window. A pending window blocks new inputs. Competing staging insert conflicts require caller rollback/retry. No lease, final reconciled status, authorized replay endpoint, publication or watermark yet.
- Existing strict whole-window publish policy remains unchanged. Final business/reference/duplicate/late/reversal reconciliation, payment and source facts, source checkpoints and lifecycle integration will be implemented in P2.3; no domain consumers may read staging as published facts.
