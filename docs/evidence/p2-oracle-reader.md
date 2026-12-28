# P2.5 local Oracle reader evidence

## Implemented

- `contracts/oracle/fake_views.sql` defines the two synthetic owner views and grants `SELECT` only to the `idcms_reader` principal.
- `backend/app/modules/ingestion/oracle_reader.py` uses fixed SQL, named bind parameters, an explicit high-water `snapshot_at` boundary, and deterministic keyset ordering. ILREP includes `report_date` between the external account key and source revision so tied updates cannot be skipped.
- The adapter accepts a connection factory, so offline tests do not install or contact an Oracle driver. Oracle DB-API dates and decimals are normalized before validation against the existing typed source contracts.
- `backend/tests/test_oracle_reader.py` covers tied timestamps across pages, bound cursor values, row validation, cursor cleanup and batch-size bounds.

## Checks

`backend/.venv/bin/pytest -q backend/tests/test_oracle_reader.py backend/tests/test_feed_contracts.py` passed with 42 tests. The focused Oracle reader suite covers the snapshot bind and ILREP tie-breaker.

Ruff check and format verification passed for the new module and tests.

## Gate status

This is local contract and fake-connection evidence only. A real Oracle instance, view creation, `SELECT` privilege verification and harmless DML denial test are **NOT RUN**. P2.5 and F03 remain in progress until the protected integration environment supplies that evidence.
