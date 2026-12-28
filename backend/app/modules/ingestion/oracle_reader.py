"""Bound, read-only extraction from the synthetic Oracle owner views.

The adapter deliberately accepts a DB-API connection factory instead of importing
an Oracle driver.  This keeps the offline profile dependency-free while making
the SQL and bind contract testable with a fake view connection and usable with
python-oracledb Thin in the protected integration profile.
"""

from collections.abc import Callable, Iterator, Mapping
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Protocol

from app.modules.ingestion.contracts import CustomerRow, IlrepRow


class Cursor(Protocol):
    def execute(self, statement: str, parameters: Mapping[str, object]) -> Any: ...

    def fetchmany(self, size: int) -> list[Mapping[str, object]]: ...

    def close(self) -> Any: ...


class Connection(Protocol):
    def cursor(self) -> Cursor: ...


ConnectionFactory = Callable[[], Connection]

_CUSTOMER_FIRST_PAGE = """
SELECT external_customer_id, source_revision, display_name, preferred_language, updated_at_utc
FROM idcms_owner.v_customer_current
WHERE updated_at_utc <= :snapshot_at
ORDER BY updated_at_utc, external_customer_id, source_revision
FETCH FIRST :batch_size ROWS ONLY
"""

_CUSTOMER_AFTER_CURSOR = """
SELECT external_customer_id, source_revision, display_name, preferred_language, updated_at_utc
FROM idcms_owner.v_customer_current
WHERE updated_at_utc <= :snapshot_at
  AND (updated_at_utc > :last_updated_at
   OR (updated_at_utc = :last_updated_at AND external_customer_id > :last_customer_id)
   OR (updated_at_utc = :last_updated_at AND external_customer_id = :last_customer_id
       AND source_revision > :last_revision))
ORDER BY updated_at_utc, external_customer_id, source_revision
FETCH FIRST :batch_size ROWS ONLY
"""

_ILREP_FIRST_PAGE = """
SELECT external_account_id, report_date, source_revision, oldest_unpaid_due_date,
       overdue_amount_aed, outstanding_amount_aed, currency, updated_at_utc
FROM idcms_owner.v_ilrep_current
WHERE updated_at_utc <= :snapshot_at
ORDER BY updated_at_utc, external_account_id, report_date, source_revision
FETCH FIRST :batch_size ROWS ONLY
"""

_ILREP_AFTER_CURSOR = """
SELECT external_account_id, report_date, source_revision, oldest_unpaid_due_date,
       overdue_amount_aed, outstanding_amount_aed, currency, updated_at_utc
FROM idcms_owner.v_ilrep_current
WHERE updated_at_utc <= :snapshot_at
  AND (updated_at_utc > :last_updated_at
   OR (updated_at_utc = :last_updated_at AND external_account_id > :last_account_id)
   OR (updated_at_utc = :last_updated_at AND external_account_id = :last_account_id
       AND report_date > :last_report_date)
   OR (updated_at_utc = :last_updated_at AND external_account_id = :last_account_id
       AND report_date = :last_report_date AND source_revision > :last_revision))
ORDER BY updated_at_utc, external_account_id, report_date, source_revision
FETCH FIRST :batch_size ROWS ONLY
"""


def _read_pages(
    factory: ConnectionFactory,
    first_statement: str,
    after_statement: str,
    model: type[CustomerRow] | type[IlrepRow],
    key_parameters: tuple[str, ...],
    key_attributes: tuple[str, ...],
    snapshot_at: datetime,
    batch_size: int,
) -> Iterator[CustomerRow | IlrepRow]:
    if batch_size < 1 or batch_size > 10_000:
        raise ValueError("batch_size must be between 1 and 10000")
    connection = factory()
    cursor = connection.cursor()
    statement = first_statement
    parameters: dict[str, object] = {"batch_size": batch_size, "snapshot_at": snapshot_at}
    try:
        while True:
            cursor.execute(statement, parameters)
            rows = cursor.fetchmany(batch_size)
            if not rows:
                return
            for raw in rows:
                row = model.model_validate(_canonicalize(dict(raw)))
                yield row
            last = model.model_validate(_canonicalize(dict(rows[-1])))
            parameters = {
                "last_updated_at": last.updated_at_utc,
                **{
                    parameter: getattr(last, attribute)
                    for parameter, attribute in zip(key_parameters, key_attributes, strict=True)
                },
                "batch_size": batch_size,
                "snapshot_at": snapshot_at,
            }
            statement = after_statement
    finally:
        cursor.close()


def _canonicalize(raw: dict[str, object]) -> dict[str, object]:
    """Convert common Oracle DB-API date/decimal values to contract text."""

    result = dict(raw)
    for key, value in result.items():
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=UTC)
            result[key] = (
                value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
            )
        elif isinstance(value, date):
            result[key] = value.isoformat()
        elif isinstance(value, Decimal):
            result[key] = format(value, ".2f")
    return result


def read_customers(
    factory: ConnectionFactory, *, snapshot_at: datetime, batch_size: int = 500
) -> Iterator[CustomerRow]:
    """Read customers in deterministic keyset order using only the owner view."""

    yield from _read_pages(
        factory,
        _CUSTOMER_FIRST_PAGE,
        _CUSTOMER_AFTER_CURSOR,
        CustomerRow,
        ("last_customer_id", "last_revision"),
        ("external_customer_id", "source_revision"),
        snapshot_at,
        batch_size,
    )


def read_ilrep(
    factory: ConnectionFactory, *, snapshot_at: datetime, batch_size: int = 500
) -> Iterator[IlrepRow]:
    """Read ILREP rows in deterministic keyset order using only the owner view."""

    yield from _read_pages(
        factory,
        _ILREP_FIRST_PAGE,
        _ILREP_AFTER_CURSOR,
        IlrepRow,
        ("last_account_id", "last_report_date", "last_revision"),
        ("external_account_id", "report_date", "source_revision"),
        snapshot_at,
        batch_size,
    )


def cursor_key(row: CustomerRow | IlrepRow) -> tuple[object, ...]:
    """Return the persisted cursor tuple for checkpointing or diagnostics."""

    if isinstance(row, CustomerRow):
        return row.updated_at_utc, row.external_customer_id, row.source_revision
    return row.updated_at_utc, row.external_account_id, row.report_date, row.source_revision
