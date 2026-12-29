"""Opt-in real Oracle owner-view and read-only grant gate."""

import os
from datetime import UTC, datetime

import pytest

from app.modules.ingestion.oracle_reader import read_customers, read_ilrep

pytestmark = pytest.mark.skipif(
    os.getenv("IDCMS_ORACLE_CI") != "1", reason="Manual Oracle integration gate"
)


def _connection():
    try:
        import oracledb
    except ImportError:
        pytest.fail(
            "Install python-oracledb in the protected Oracle test environment", pytrace=False
        )
    return oracledb.connect(
        user=os.environ["IDCMS_ORACLE_USERNAME"],
        password=os.environ["IDCMS_ORACLE_PASSWORD"],
        dsn=os.environ["IDCMS_ORACLE_CONNECT_STRING"],
    )


def _database_error():
    import oracledb

    return oracledb.DatabaseError


def test_reader_can_extract_only_owner_views():
    snapshot = datetime(2027, 1, 4, 9, tzinfo=UTC)
    connection = _connection()
    try:
        customers = list(read_customers(lambda: connection, snapshot_at=snapshot, batch_size=10))
        ilrep = list(read_ilrep(lambda: connection, snapshot_at=snapshot, batch_size=10))
        assert [row.external_customer_id for row in customers] == ["DEMO-C-001"]
        assert [row.external_account_id for row in ilrep] == ["DEMO-A-001"]
        assert ilrep[0].currency == "AED"
    finally:
        connection.close()


def test_reader_cannot_read_base_tables_or_modify_data():
    connection = _connection()
    try:
        cursor = connection.cursor()
        with pytest.raises(_database_error()):
            cursor.execute("SELECT COUNT(*) FROM idcms_owner.customer_current")
        with pytest.raises(_database_error()):
            cursor.execute("UPDATE idcms_owner.v_customer_current SET display_name = 'x'")
        cursor.close()
    finally:
        connection.close()
