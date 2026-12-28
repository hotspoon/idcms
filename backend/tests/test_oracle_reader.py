from datetime import UTC, datetime

import pytest

from app.modules.ingestion.oracle_reader import cursor_key, read_customers, read_ilrep


class FakeCursor:
    def __init__(self, pages):
        self.pages = iter(pages)
        self.calls = []
        self.closed = False

    def execute(self, statement, parameters):
        self.calls.append((statement, parameters))

    def fetchmany(self, size):
        return next(self.pages)

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, pages):
        self.cursor_instance = FakeCursor(pages)

    def cursor(self):
        return self.cursor_instance


def test_customer_reader_uses_bound_keyset_and_preserves_ties():
    timestamp = datetime(2027, 1, 4, 8, tzinfo=UTC)
    connection = FakeConnection(
        [
            [
                {
                    "external_customer_id": "DEMO-C-001",
                    "source_revision": 1,
                    "display_name": "Synthetic One",
                    "preferred_language": "en",
                    "updated_at_utc": timestamp,
                }
            ],
            [
                {
                    "external_customer_id": "DEMO-C-002",
                    "source_revision": 2,
                    "display_name": "Synthetic Two",
                    "preferred_language": "ar",
                    "updated_at_utc": timestamp,
                }
            ],
            [],
        ]
    )

    rows = list(
        read_customers(
            lambda: connection,
            snapshot_at=datetime(2027, 1, 4, 8, tzinfo=UTC),
            batch_size=1,
        )
    )

    assert [row.external_customer_id for row in rows] == ["DEMO-C-001", "DEMO-C-002"]
    assert len(connection.cursor_instance.calls) == 3
    first_sql, first_params = connection.cursor_instance.calls[0]
    second_sql, second_params = connection.cursor_instance.calls[1]
    assert ":batch_size" in first_sql and ":last_customer_id" not in first_sql
    assert "updated_at_utc <= :snapshot_at" in first_sql
    assert ":last_customer_id" in second_sql
    assert first_params == {
        "batch_size": 1,
        "snapshot_at": timestamp,
    }
    assert second_params["last_customer_id"] == "DEMO-C-001"
    assert second_params["last_updated_at"] == timestamp
    assert connection.cursor_instance.closed


def test_ilrep_reader_validates_rows_and_closes_cursor_on_error():
    connection = FakeConnection(
        [
            [
                {
                    "external_account_id": "DEMO-A-001",
                    "report_date": "2027-01-04",
                    "source_revision": 1,
                    "oldest_unpaid_due_date": "2026-11-20",
                    "overdue_amount_aed": "100.00",
                    "outstanding_amount_aed": "500.00",
                    "currency": "AED",
                    "updated_at_utc": "2027-01-04T08:00:00Z",
                },
                {
                    "external_account_id": "DEMO-A-002",
                    "report_date": "2027-01-04",
                    "source_revision": 1,
                    "oldest_unpaid_due_date": "2027-01-05",
                    "overdue_amount_aed": "100.00",
                    "outstanding_amount_aed": "500.00",
                    "currency": "AED",
                    "updated_at_utc": "2027-01-04T08:00:00Z",
                },
            ]
        ]
    )

    iterator = read_ilrep(
        lambda: connection,
        snapshot_at=datetime(2027, 1, 4, 8, tzinfo=UTC),
        batch_size=2,
    )
    assert next(iterator).external_account_id == "DEMO-A-001"
    with pytest.raises(ValueError, match="valid due date"):
        next(iterator)
    assert connection.cursor_instance.closed
    assert "report_date, source_revision" in connection.cursor_instance.calls[0][0]


def test_cursor_key_is_deterministic_for_both_contracts():
    row = next(
        iter(
            read_customers(
                lambda: FakeConnection(
                    [
                        [
                            {
                                "external_customer_id": "DEMO-C-001",
                                "source_revision": 1,
                                "display_name": "Synthetic One",
                                "preferred_language": "en",
                                "updated_at_utc": "2027-01-04T08:00:00Z",
                            }
                        ],
                        [],
                    ]
                ),
                snapshot_at=datetime(2027, 1, 4, 8, tzinfo=UTC),
            )
        )
    )
    assert cursor_key(row) == (datetime(2027, 1, 4, 8, tzinfo=UTC), "DEMO-C-001", 1)


def test_batch_size_is_bounded_before_opening_connection():
    with pytest.raises(ValueError, match="batch_size"):
        list(
            read_customers(
                lambda: pytest.fail("connection must not open"),
                snapshot_at=datetime(2027, 1, 4, 8, tzinfo=UTC),
                batch_size=0,
            )
        )
