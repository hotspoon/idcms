# P2.1–P2.2 local evidence

Date: 2026-12-28. Native macOS workspace, existing Python 3.13 locked virtual environment. No cloud or active user database access.

## Local implementation
- Strict manifest, file parsing, source row contracts, generated schemas and hashed fixture CSVs.
- AFS/payment preflight CLI: no publish or DB access.
- Internal caller-owned staging transaction with 250-row batches, masked rejects, preflight totals, reviewed correction link and audit.
- Revision 0005_staging: additive forward-only, SQLite disposable migration/metadata and SQL Server preview. Existing P1 fact tables are unchanged.

## Observed checks
- Golden payment fixture: exit 0, 4 observed/4 format-valid rows, AED 350.00 source total (includes identical duplicate), published false.
- Rejected payment fixture: exit 1, 4 observed/3 valid, AED 350.00 source total, one invalid currency, published false.
- AFS fixture: exit 0, 1 observed/1 valid, no amount control, published false.
- Backend full regression: 103 passed, 2 manual MSSQL gates skipped; one existing TestClient deprecation warning. Latest post-edit checks recorded in PROJECT_STATUS.md.
- Staging tests include exact replay, invalid bytes, reviewed parent, rollback/no domain writes, pending window and exact large control totals across multiple chunks.
- Real MSSQL P2 test prepared (manual existing workflow), NOT_RUN. Real Oracle view/grant integration NOT_RUN.
- Git commit rejected by workspace .git protection; no push. No assertion of a phase pass.

## Remaining
Source revisions and cross-feed references, duplicate and reversal reconciliation, atomic facts/contiguous watermark, durable lease/recovery/fencing, downstream gating, operator API/UI, full job CLI and real DB tests. Do not treat preflight success as published facts.
