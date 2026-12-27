# 03 — Business workflows and policy

All thresholds below are portfolio assumptions, not a real bank's policy. Money is AED Decimal(19,2), dates are Asia/Dubai business dates; timestamps UTC. No actual payment collection or credit decision. An account is the unit of collections, may have many historical cases but at most one open case.

## 3.1 DPD and collection strategy
Source report snapshot includes oldest unpaid contractual due date and amount overdue as of report_date. DPD = max(0, report_date minus oldest_unpaid_due_date in calendar days) when overdue_amount > 0; no overdue -> 0 (even if a stale due date is present). An overdue amount with missing due date or a future oldest unpaid date is rejected; do not infer date from payment feed. Only fully reconciled snapshots are authoritative. Same-day overdue can be bucket CURRENT but flagged overdue for review; no allocation until DPD >= 1. Active cases with positive overdue balance enter collections when DPD >= 1. DPD decreasing to 0 with positive overdue remains review-needed, not cured. Close case as CURED only when overdue_amount == 0 on a newer verified snapshot. Settlement approval alone never cures.

| DPD | Bucket | Default strategy |
|---|---|---|
| 0 | CURRENT | No new collection action; verify same-day overdue |
| 1–30 | EARLY | Soft reminder |
| 31–60 | MID | Collector contact |
| 61–90 | LATE | Specialized collection |
| 91+ | SEVERE | Supervisor review |
| missing/impossible | REJECT | Data exception |

These bucket intervals are inclusive, exhaustive and non-overlapping for valid DPD. They are seeded into versioned rules; new approved versions may change cutoffs with validation. Portfolio KPI roll/cure uses fixed default baseline bucket mapping across periods or explicitly same reporting taxonomy version, not changed segmentation definitions mid-period.

### Confirmed P1.3 case policy (2026-12-27)

A newer verified zero-overdue snapshot closes the OPEN case as CURED and ends its active assignment atomically. A later qualifying delinquency creates a new case, never reopens the cured record. Collector access ends with assignment; supervisor current team scope and auditor masked global access retain historical case visibility. P1.3a fixtures demonstrate read states; P1.3b implements the transition service for already verified internal facts. Compare (report_date, source_revision): a higher revision for the same date is a newer verified snapshot, while an earlier key is retained for historical queries without changing the current case. P2 owns verification and publication; P1.3 does not expose a snapshot write endpoint. Task/PTP effects remain a P4 policy checkpoint.

## 3.2 Rule version and approval
```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: validate + submit
    SUBMITTED --> REJECTED: distinct checker rejects
    SUBMITTED --> APPROVED: distinct checker approves
    APPROVED --> ACTIVE: effective date reached
    ACTIVE --> RETIRED: superseded at next activation
    REJECTED --> [*]
    RETIRED --> [*]
```

One ruleset initially named COLLECTION_POLICY; each version has immutable JSON payload/hash on submit, effective_from business date, exclusive effective_to when superseded, checker actor/time and preview impact. Create a new draft instead of editing submitted/approved payload. Rejected drafts may be cloned into new version; never reopen historical row. Approved effective_from must be strictly later than current business date at approval (except controlled initial seed), and unique within ruleset; no backdating. Check approval actor != maker and checker != submitting actor, permission at decision time and current version/hash. Activation is idempotent, executed in transaction under ruleset lock, closes previous half-open interval, and detects overlap. Resolve by effective date, not job wall clock. Score/assignment stores exact rule version and input snapshot. If no effective validated version, block job and alert. Simulation preview uses selected snapshot and draft, writes no case state.

### DSL (contracts/rules.example.json)
Typed schema with bucket ranges, integer priority weights, bounded score caps, supported condition operators, strategy mapping and a constrained allocation ranking policy. Allow only whitelisted fields/types/ranges; reject unknown fields/operators, unsorted/overlapping/gapped buckets, invalid strategy/skills, negative weights, unsupported schema versions and overly large JSON. No expression evaluation, executable scripts, user SQL, external URL or arbitrary regex. All logic is deterministic; keep decision factors.

Default priority score = min(100, bucket base + balance bonus + broken-PTP bonus).
- Bucket bases CURRENT 0, EARLY 10, MID 30, LATE 50, SEVERE 70.
- Overdue AED >= 5,000 bonus 15; >= 20,000 bonus 25 (highest applicable tier only).
- At least one BROKEN finalized promise in previous 30 business dates (excluding current date if no final event yet) bonus 15. Use dated status as of evaluation, not today's latest.
- CURRENT always score 0. Persist factor breakdown, total, version, report_date, snapshot_id, computed_at.
- Strategy maps bucket to required skill(s) and escalation days; rule version controls it. Language requirement from customer preferred_language; missing defaults to configured en and is flagged.

## 3.3 Allocation
```mermaid
flowchart TD
    A["Published cases and active rule"] --> B["Sort: score DESC, DPD DESC, account key ASC"]
    B --> C["Next unassigned or invalidly assigned case"]
    C --> D["Filter scope, active staff, skills, language, capacity"]
    D --> E{"Eligible candidates?"}
    E -->|No| U["UNASSIGNED + reason + supervisor task"]
    E -->|Yes| F["Prefer eligible previous collector"]
    F --> G["Rank: workload ratio ASC, collector UUID ASC"]
    G --> H["Dry-run proposed assignment"]
    H --> I{"Apply requested?"}
    I -->|No| R["Return preview"]
    I -->|Yes| J["Lock account + candidate capacity; recheck"]
    J --> K{"Eligible and capacity still valid?"}
    K -->|No| D
    K -->|Yes| L["Commit assignment + audit"]
    L --> C
```

Eligibility: collector enabled, belongs to case team, required strategy skills, language or explicit approved fallback policy, active assignments < positive capacity. Capacity = count of current open case assignments (one per case), not new assignments today. Existing eligible assignment is retained (does not consume capacity twice); if eligibility changes, reallocation may release old assignment and assign new within one transaction. Existing assignment at full capacity still valid. Continuity favors most recent eligible previous collector. Compare workload ratio by exact numeric comparison, then UUID canonical ascending. Do not force assign when no eligible staff. Planner uses a snapshot; apply locks case then relevant collectors in stable order (consistent DB lock order), recalculates live load and eligibility under locks and records changed result. Max retry for contention, leave task on failure. Unique active assignment, no overcapacity, one audit decision per assignment change. Manual override requires same hard scope/skill/language/capacity checks plus supervisor reason; exceptional capacity changes separately approved, audited.

## 3.4 Promise to pay (PTP)
```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: confirm
    PENDING --> CANCELLED
    ACTIVE --> CANCELLED: approved policy reason before due
    ACTIVE --> SUPERSEDED: replace with new promise
    ACTIVE --> KEPT: finalize after cutoff
    ACTIVE --> PARTIALLY_KEPT: finalize after cutoff
    ACTIVE --> BROKEN: finalize after cutoff
    KEPT --> PARTIALLY_KEPT: reversal or correction
    KEPT --> BROKEN: reversal or correction
    PARTIALLY_KEPT --> KEPT: late-arriving eligible posting
    PARTIALLY_KEPT --> BROKEN: reversal
    BROKEN --> KEPT: late-arriving eligible posting
    BROKEN --> PARTIALLY_KEPT: late-arriving eligible posting
```

- One ACTIVE promise per account; amount > 0 and <= overdue_amount verified at creation; due_date >= made business date; creation/confirmation record actor, version, currency and explicit due date. No editing after confirmation, replace with new linked promise; replacement ends previous match window and needs reason.
- PENDING is unconfirmed and excluded from metrics. CANCELLED/SUPERSEDED are terminal and excluded from finalized denominator; cancellation or replacement permitted before original due-day cutoff only, with reason. Already matched amounts remain associated with ended promise; no reassignment to replacement. Replacement uses subsequent payment window; preserve prior payment allocation.
- To avoid payment double use, match only posted valid account-specific AED payment after activation instant, with effective business date <= due_date (grace = 0 in v1). If due date is today, deadline = next day 00:00 Dubai exclusive. Payment event ID/source key unique. No new matching to canceled/superseded promise after its end. Matching occurs in transaction locking payment/account; store immutable signed allocations and unique payment-event/target keys.
- Payments may arrive late from source: if their effective date/instant was in a valid promise window, recompute finalized promised status and append correction history. Positive payment made after deadline never retroactively counts as on-time; show as late recovery separately. For overlapping legacy windows reject and alert, not allocate twice. Where multiple sequential promises exist, earliest eligible activation then promise UUID; cap matched positive amounts at promise remaining, unmatched amount remains unallocated to PTP (not a second credit). Corrections inherit the original match window, even if the reversal event occurs after the promise cutoff. For partial reversals, calculate cumulative target reversal per original match as ROUND_HALF_UP(original_match_amount * cumulative_reversed_payment_amount / original_payment_amount, 2), capped at original_match_amount; insert only the difference from previously allocated reversal as a negative match row. Preserve the reversal event’s own date for net cash-flow reporting. This cumulative approach prevents rounding drift. Original payment reference required; out-of-order reversal stays in reject queue, replay after original accepted. Aggregate net eligible payments (floor zero) for classification.
- Finalize when due-day cutoff has passed AND payment feed completeness watermark reaches the cutoff, else leave ACTIVE with due/data-pending indicator. If net >= promised -> KEPT; 0 < net < promised -> PARTIALLY_KEPT; net == 0 -> BROKEN. Before due cutoff show matched progress, not final status. Repeat jobs safe. Final classifications and corrections trigger deduped outbox escalation where needed. Preserve original classification, corrected classification and source run; reporting uses latest state as of cutoff.
- One payment applied to PTP is not a payment transfer or account-balance calculation. Source snapshot is authoritative for balance.

```mermaid
sequenceDiagram
    participant C as Collector
    participant A as API / PTP service
    participant DB as SQL Server
    participant J as Payment job
    C->>A: Confirm PTP (idempotency + version)
    A->>DB: Scope + lock + create active PTP + audit
    J->>DB: Publish reconciled unique postings
    J->>DB: Lock account/event, insert matching rows
    J->>DB: Verify cutoff completeness, compute net
    J->>DB: Append status history + outbox + audit atomically
    A-->>C: Current progress / final status
```

## 3.5 Approval / delegation of authority
Request type SETTLEMENT is proposed concession (waived amount in AED), not payment or write-off execution. Must be >0, <= latest verified outstanding balance, immutable submitted payload; portfolio example thresholds:
- TEAM_SUPERVISOR: 0.01–1,000.00 AED
- APPROVAL_OFFICER: >1,000.00–10,000.00 AED
- SENIOR_APPROVAL_OFFICER: >10,000.00 AED
Use tier + team scope, effective delegated permission rows with [valid_from, valid_to); higher tier may approve lower tiers only when explicitly authorized. First two tiers and senior are approval-officer grants (supervisor can hold appropriate grant). Requester/submitter cannot approve. At decision time revalidate actual balance, account scope, active grant, approver != requester, pending state/version and payload hash. If balance changed materially (any change to assumed balance in v1) reject as stale; create fresh request. Unapproved or rejected requests have no effect.
```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> APPROVED: eligible independent approver
    SUBMITTED --> REJECTED
    SUBMITTED --> WITHDRAWN: requester before decision
    APPROVED --> [*]
    REJECTED --> [*]
    WITHDRAWN --> [*]
```
Approval atomically writes decision, approved settlement terms (simulated, no core mutation), audit and outbox. Rule version approval uses its own explicit state machine and independent checker role; approval UI may share infrastructure, but never contains generic arbitrary action dispatch. Settlement cancellation or renegotiation requires new request.

## 3.6 Tasks, reminders and escalation
- Contact task due based on strategy days (1/2/3/1 seed). Reminders: day before PTP due and due day, if ACTIVE; record mock output only. Broken/partial PTP escalates to supervisor; correction can resolve open escalation if now KEPT.
- Task states OPEN -> IN_PROGRESS -> RESOLVED; CANCELLED permitted with reason. Dedup keys use event type, entity ID, effective event/date and transition revision. Retry notification delivery uses same message ID; new correction uses new revision. No real contact.
- Run failure alerts include feed/run, severity, counts, no record data or secrets. Stale sources visible as alert. Manual replay requires data operator and reason.

## 3.7 KPIs (snapshot-based, not real bank definitions)
Report window [start_date, end_date] inclusive. Reporting as_of timestamp is provided and resolves effective classifications and latest snapshot versions available at that cutoff. No changing cohorts when a report reruns with same inputs.
- Cure rate: distinct accounts overdue with DPD >=1 at start snapshot AND overdue_amount=0 at end snapshot / eligible start accounts with known end snapshot. Missing end reported separately; closed/write-off or status not verified is not a cure. Denominator 0 -> null.
- Roll rate A->B: distinct accounts in baseline bucket A at start and B at end / start accounts with known end snapshot. Matrix includes all baseline buckets; missing/unknown explicitly reported, zero denominator null. Remain in same bucket counts in diagonal.
- PTP kept rate: KEPT finalized promises with due date in window / all finalized KEPT, PARTIALLY_KEPT, BROKEN promises for window, as_of cutoff. Active data-delayed due promises, PENDING, CANCELLED, SUPERSEDED separately displayed. Distinct promise IDs, not payment rows. No unfinalized denominator.
- Recovery amount: sum signed reconciled AED payment events with effective date in window, excluding rejected/unpublished facts; reversals net amounts. Label cash-flow measure, not cure.
- Allocation coverage: assigned open cases / eligible open cases (eligible = DPD>=1 and valid snapshot, even if no candidate); list unassigned reasons.
Show numerator, denominator, data completeness, report_date, snapshot/run IDs, policy taxonomy, generated_at. No fabricated historical data.
