from argparse import Namespace
from collections.abc import Iterator
from datetime import datetime
from io import StringIO
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Table, inspect, select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core import db
from app.core.config import PROJECT_ROOT, Settings
from app.modules.identity.models import AppUser, Role, RoleCode, Team, TeamMember, UserRole

NOW = datetime(2027, 1, 4, 8, 0)
USER = UUID(int=1)
ROLE = UUID(int=2)
TEAM = UUID(int=3)
UNKNOWN = UUID(int=999)
FILE_URL = "sqlite+pysqlite:///data/idcms.sqlite"


def config(connection: Connection | None = None) -> Config:
    result = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
    if connection is not None:
        result.attributes["connection"] = connection
    return result


@pytest.fixture
def migrated() -> Iterator[Connection]:
    engine = db.build_engine(Settings(_env_file=None, database_url="sqlite+pysqlite:///:memory:"))
    try:
        with engine.begin() as connection:
            command.upgrade(config(connection), "head")
            yield connection
    finally:
        engine.dispose()


def user_values() -> dict[str, object]:
    return {
        "id": USER,
        "username": "collector-demo",
        "external_subject": "fixture:collector-demo",
        "created_at": NOW,
        "updated_at": NOW,
    }


def seed(connection: Connection) -> None:
    connection.execute(AppUser.__table__.insert(), user_values())
    connection.execute(Role.__table__.insert(), {"id": ROLE, "code": RoleCode.COLLECTOR})
    connection.execute(
        Team.__table__.insert(),
        {"id": TEAM, "code": "TEAM-A", "created_at": NOW, "updated_at": NOW},
    )
    connection.execute(UserRole.__table__.insert(), {"user_id": USER, "role_id": ROLE})
    connection.execute(TeamMember.__table__.insert(), {"team_id": TEAM, "user_id": USER})


def test_upgrade_idempotent_and_models_match(migrated: Connection) -> None:
    command.upgrade(config(migrated), "head")
    command.check(config(migrated))
    assert set(inspect(migrated).get_table_names()) == {
        "alembic_version",
        "auth_session",
        "audit_event",
        "app_user",
        "role",
        "team",
        "team_member",
        "user_role",
        "customer",
        "account",
        "loan_snapshot",
        "case_record",
        "assignment",
        "customer_history",
        "account_history",
        "team_member_history",
        "job_run",
        "staging_row",
        "reject_record",
        "recon_result",
        "feed_checkpoint",
        "feed_lease",
        "payment_fact",
        "operation_key",
        "operational_alert",
        "rule_version",
        "promise_to_pay",
        "payment_match",
        "approval_request",
        "outbox_event",
    }
    assert migrated.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == (
        "0011_outbox"
    )


def test_identity_defaults_and_persisted_links(migrated: Connection) -> None:
    seed(migrated)
    row = migrated.execute(select(AppUser.__table__)).mappings().one()
    assert row["id"] == USER
    assert row["enabled"] is True
    assert row["capacity"] == 0
    assert row["row_version"] == 1
    assert row["password_hash"] is None
    assert migrated.execute(select(TeamMember.__table__.c.enabled)).scalar_one() is True


@pytest.mark.parametrize(
    ("table", "values"),
    [
        (
            AppUser.__table__,
            {**user_values(), "id": UUID(int=4), "external_subject": "fixture:different"},
        ),
        (
            AppUser.__table__,
            {**user_values(), "id": UUID(int=4), "username": "different"},
        ),
        (
            AppUser.__table__,
            {
                **user_values(),
                "id": UUID(int=4),
                "username": "different",
                "external_subject": "fixture:different",
                "capacity": -1,
            },
        ),
        (
            AppUser.__table__,
            {
                **user_values(),
                "id": UUID(int=4),
                "username": "different",
                "external_subject": "fixture:different",
                "row_version": 0,
            },
        ),
        (Role.__table__, {"id": UUID(int=4), "code": "UNKNOWN"}),
        (Role.__table__, {"id": UUID(int=4), "code": RoleCode.COLLECTOR}),
        (UserRole.__table__, {"user_id": USER, "role_id": ROLE}),
        (UserRole.__table__, {"user_id": UNKNOWN, "role_id": ROLE}),
        (UserRole.__table__, {"user_id": USER, "role_id": UNKNOWN}),
        (TeamMember.__table__, {"team_id": TEAM, "user_id": USER}),
        (TeamMember.__table__, {"team_id": UNKNOWN, "user_id": USER}),
        (TeamMember.__table__, {"team_id": TEAM, "user_id": UNKNOWN}),
    ],
)
def test_invalid_and_duplicate_identity_rows(
    migrated: Connection, table: Table, values: dict[str, object]
) -> None:
    seed(migrated)
    with pytest.raises(IntegrityError), migrated.begin_nested():
        migrated.execute(table.insert(), values)


def test_all_blueprint_role_codes_accepted(migrated: Connection) -> None:
    migrated.execute(
        Role.__table__.insert(),
        [{"id": UUID(int=i + 10), "code": role} for i, role in enumerate(RoleCode)],
    )
    assert set(migrated.execute(select(Role.__table__.c.code)).scalars()) == set(RoleCode)


def test_persistent_file_requires_explicit_creation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path.resolve()
    monkeypatch.setattr(db, "PROJECT_ROOT", path)
    settings = Settings(_env_file=None, database_url=FILE_URL)
    engine = db.build_engine(settings)
    try:
        with pytest.raises(OperationalError):
            db.check_database(engine)
        assert not (path / "data").exists()
    finally:
        engine.dispose()
    # Exercise the CLI's real online env path, not just an injected connection.
    monkeypatch.setenv("DATABASE_URL", FILE_URL)
    migration_config = config()
    migration_config.cmd_opts = Namespace(x=["create=true"])
    command.upgrade(migration_config, "head")
    command.check(config())
    runtime_seed = db.build_engine(settings)
    try:
        with runtime_seed.begin() as connection:
            seed(connection)
    finally:
        runtime_seed.dispose()
    runtime = db.build_engine(settings)
    try:
        with runtime.connect() as connection:
            assert connection.execute(select(AppUser.__table__.c.id)).scalar_one() == USER
            assert connection.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
    finally:
        runtime.dispose()


def test_sql_server_preview_is_not_integration() -> None:
    output = StringIO()
    cfg = config()
    cfg.output_buffer = output
    cfg.cmd_opts = Namespace(x=["dialect=mssql"])
    command.upgrade(cfg, "head", sql=True)
    ddl = output.getvalue().upper()
    assert "UNIQUEIDENTIFIER" in ddl
    assert "DATETIME2(6)" in ddl
    assert "NVARCHAR(128)" in ddl
    assert "CK_APP_USER_CAPACITY" in ddl
    assert "CREATE TABLE APP_USER" in ddl
    assert "CREATE TABLE AUTH_SESSION" in ddl
    assert "ISJSON(MASKED_AFTER)" in ddl
    assert "NVARCHAR(MAX)" in ddl
    assert "CREATE UNIQUE INDEX UX_CASE_OPEN" in ddl
    assert "WHERE CLOSED_AT IS NULL" in ddl
    assert "CREATE UNIQUE INDEX UX_ASSIGNMENT_ACTIVE" in ddl
    assert "WHERE ENDED_AT IS NULL" in ddl
    assert "CREATE UNIQUE INDEX UX_CUSTOMER_HISTORY_OPEN" in ddl
    assert "SYSUTCDATETIME()" in ddl
    assert "INSERT INTO TEAM_MEMBER_HISTORY" in ddl
    assert "NUMERIC(19, 2)" in ddl


def test_downgrade_refused(migrated: Connection) -> None:
    with pytest.raises(RuntimeError, match="Forward-only"):
        command.downgrade(config(migrated), "base")
    assert "app_user" in inspect(migrated).get_table_names()


def test_history_upgrade_backfills_existing_without_inventing_past() -> None:
    from datetime import timedelta

    from sqlalchemy.orm import Session

    from app.modules.cases.history import account_at, customer_at, membership_at
    from app.modules.cases.models import Account, Customer

    engine = db.build_engine(Settings(_env_file=None, database_url="sqlite+pysqlite:///:memory:"))
    customer_id, account_id = UUID(int=100), UUID(int=101)
    try:
        with engine.begin() as connection:
            cfg = config(connection)
            command.upgrade(cfg, "0003_cases")
            seed(connection)
            connection.execute(
                Customer.__table__.insert(),
                {
                    "id": customer_id,
                    "source_system": "SYNTHETIC",
                    "external_customer_id": "C-TEST",
                    "display_name": "Synthetic Existing",
                    "preferred_language": "en",
                },
            )
            connection.execute(
                Account.__table__.insert(),
                {
                    "id": account_id,
                    "customer_id": customer_id,
                    "team_id": TEAM,
                    "source_system": "SYNTHETIC",
                    "external_account_id": "A-TEST",
                    "product_code": "RETAIL_LOAN",
                    "status": "ACTIVE",
                },
            )
            command.upgrade(cfg, "head")
            command.check(cfg)
            with Session(bind=connection) as session:
                future = datetime(2099, 1, 1)
                customer = customer_at(session, customer_id, future)
                account = account_at(session, account_id, future)
                member = membership_at(session, TEAM, USER, future)
                assert customer.display_initial == "S" and customer.preferred_language == "en"
                assert account.team_id == TEAM and member.enabled
                assert (
                    customer_at(
                        session, customer_id, customer.valid_from_utc - timedelta(microseconds=1)
                    )
                    is None
                )
                assert (
                    account_at(
                        session, account_id, account.valid_from_utc - timedelta(microseconds=1)
                    )
                    is None
                )
                assert (
                    membership_at(
                        session, TEAM, USER, member.valid_from_utc - timedelta(microseconds=1)
                    )
                    is None
                )
                assert session.get(Customer, customer_id).display_name == "Synthetic Existing"
    finally:
        engine.dispose()
