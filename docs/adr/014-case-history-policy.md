# ADR 014 — Case lifecycle, current scope and effective history

Accepted by user on 2026-12-27 (first recommended choice for all three decisions).

- Closed CURED cases remain visible to supervisors with current authority over the account's team and auditors. Collectors lose access when assignment ends; only active assigned open cases within an active membership are visible. Historical queries never grant extra authority. Multiple authorized roles combine their permitted scopes.
- A newer verified zero-overdue snapshot closes a case and its active assignment in one transaction; a later qualifying delinquency creates a new case. Do not reopen the old case. PTP/task effects remain a P4 checkpoint.
- Customer/account/team membership history uses half-open UTC periods, atomically closes old and opens new; no backdating in P1.3. No invented pre-migration history.
- Implement in two incremental slices: P1.3a demonstrates scoped read state using a four-case synthetic fixture with masked data; P1.3b implements effective history and verified snapshot transitions. No fake ingestion or case mutation endpoints. P2 will own the publication/job provenance contract; P3 adds scoring/allocation.

Real SQL Server constraints/concurrency and permissions remain separate required evidence.

Implementation note: P1.3b is locally tested. History mutation services accept a trusted UTC clock and explicit service/trace/run context; caller-owned transactions roll back on conflicts. Snapshot publication takes an already-verified fact and a run ID, compares report date plus revision, preserves historical late facts, rejects inconsistent duplicates, and applies case/assignment changes and audit atomically. Account routing and membership edits re-authorize reads from current state; P3 handles assignment eligibility reconciliation. P2 must implement actual source verification and durable publication/run provenance before invoking this service. Outbox and task/PTP effects remain later phases.
