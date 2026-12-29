"""Opt-in gate on an isolated SQL Server Developer container, never on a live database."""

import os
import platform
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine, event, func, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.modules.cases.changes import ChangeConflict, ChangeContext
from app.modules.cases.history import customer_at, customer_change, membership_at
from app.modules.cases.lifecycle import VerifiedSnapshot, apply_verified_snapshot
from app.modules.cases.models import Assignment, CaseRecord, LoanSnapshot
from app.modules.cases.seed import seed_cases
from app.modules.identity.models import AppUser, Team, TeamMember
from app.modules.identity.seed import fixture_id, seed_identity
from app.modules.identity.service import HASHER

pytestmark = pytest.mark.skipif(os.getenv("IDCMS_MSSQL_CI") != "1", reason="Manual SQL Server gate")
NOW = datetime(2027, 1, 4, 8, tzinfo=UTC)
PASSWORD = "synthetic-integration-only-123"
HEADERS = {"Origin": "http://127.0.0.1:5173", "X-IDCMS-CSRF": "1"}


def engine_for(database: str, *, admin: bool = False):
    # Fixed loopback target; the self-signed certificate exception is CI-only.
    url = URL.create(
        "mssql+pyodbc",
        username="sa",
        password=os.environ["IDCMS_MSSQL_PASSWORD"],
        host="127.0.0.1",
        port=1433,
        database=database,
        query={
            "driver": "ODBC Driver 18 for SQL Server",
            "Encrypt": "yes",
            "TrustServerCertificate": "yes",
        },
    )
    engine = create_engine(
        url,
        hide_parameters=True,
        poolclass=NullPool,
        connect_args={"timeout": 4},
        **({"isolation_level": "AUTOCOMMIT"} if admin else {}),
    )

    @event.listens_for(engine, "connect")
    def set_timeout(connection, _record):
        connection.timeout = 15

    @event.listens_for(engine, "handle_error")
    def report_error(context):
        # CI diagnostics only: never print raw exception, connection URL or bind values.
        args = getattr(context.original_exception, "args", ())
        state = args[0] if args and isinstance(args[0], str) else ""
        state = state if re.fullmatch(r"[A-Z0-9]{5}", state) else "unknown"
        native_codes = re.findall(r"\((-?\d+)\)", str(args[1])) if len(args) > 1 else []
        operation = (
            context.statement.lstrip().split(maxsplit=1)[0].upper()
            if context.statement
            else "CONNECT"
        )
        if operation not in {"SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "CONNECT"}:
            operation = "OTHER"
        print(
            f"CI DB diagnostic: operation={operation} sqlstate={state} "
            f"native={','.join(native_codes) or 'unknown'}"
        )
        # Syntax errors on parameterized SELECTs: show the actual placeholder template,
        # never the bound values or connection details. Restricted to the synthetic CI fixture.
        if operation == "SELECT" and "102" in native_codes and "?" in (context.statement or ""):
            print(f"CI SELECT template: {context.statement}")

    return engine


@pytest.fixture
def sql_server():
    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    assert os.environ.get("IDCMS_MSSQL_PASSWORD"), "Missing CI-generated password"
    master = engine_for("master", admin=True)
    database = f"idcms_ci_{uuid4().hex[:12]}"
    try:
        deadline = time.monotonic() + 120
        while True:
            try:
                with master.connect() as connection:
                    edition, name, version = connection.execute(
                        text(
                            "SELECT CAST(SERVERPROPERTY('Edition') AS nvarchar(128)), "
                            "CAST(SERVERPROPERTY('MachineName') AS nvarchar(128)), "
                            "CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(128))"
                        )
                    ).one()
                    assert "Developer" in edition and name == "idcms-p2-sql"
                    assert (
                        connection.scalar(text("SELECT DB_ID(:database)"), {"database": database})
                        is None
                    )
                    connection.execute(text(f"CREATE DATABASE [{database}]"))
                    print(f"Real SQL Server {edition}, version {version}")
                break
            except OperationalError:
                if time.monotonic() >= deadline:
                    pytest.fail("SQL Server not ready within timeout", pytrace=False)
                time.sleep(3)
    finally:
        master.dispose()
    engine = engine_for(database)
    try:
        yield engine
    finally:
        engine.dispose()
        cleanup = engine_for("master", admin=True)
        try:
            with cleanup.begin() as connection:
                connection.execute(
                    text(f"ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                )
                connection.execute(text(f"DROP DATABASE [{database}]"))
        finally:
            cleanup.dispose()


def migration(engine, revision):
    with engine.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, revision)


def login(client, name):
    response = client.post(
        "/api/v1/auth/login", headers=HEADERS, json={"username": name, "password": PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_p1_gate_on_real_sql_server(sql_server):
    migration(sql_server, "0003_cases")
    sessions = sessionmaker(sql_server)
    # Upgrade an existing identity without pretending to know pre-migration history.
    # Existing P1.3 seed now requires history, so use actual pre-0004 identity rows.

    with sessions.begin() as session:
        session.add(
            AppUser(
                id=fixture_id("legacy-ci"),
                external_subject="fixture:legacy-ci",
                username="legacy-ci",
                created_at=NOW.replace(tzinfo=None),
                updated_at=NOW.replace(tzinfo=None),
            )
        )
        session.add(
            Team(
                id=fixture_id("legacy-team"),
                code="LEGACY-CI",
                created_at=NOW.replace(tzinfo=None),
                updated_at=NOW.replace(tzinfo=None),
            )
        )
        session.flush()
        session.add(TeamMember(team_id=fixture_id("legacy-team"), user_id=fixture_id("legacy-ci")))
    migration(sql_server, "head")
    migration(sql_server, "head")
    with sessions.begin() as session:
        assert session.get(AppUser, fixture_id("legacy-ci"))
        baseline = membership_at(
            session, fixture_id("legacy-team"), fixture_id("legacy-ci"), datetime(2099, 1, 1)
        )
        assert baseline and baseline.enabled
        assert (
            membership_at(
                session,
                fixture_id("legacy-team"),
                fixture_id("legacy-ci"),
                baseline.valid_from_utc - timedelta(microseconds=1),
            )
            is None
        )
        encoded = HASHER.hash(PASSWORD)
        for user in ("collector-a", "collector-b", "supervisor-a", "auditor", "platform-admin"):
            assert seed_identity(session, user, encoded, NOW.replace(tzinfo=None))
        assert seed_cases(session, NOW.replace(tzinfo=None))
        session.flush()
        assert not seed_cases(session, NOW.replace(tzinfo=None))

    now = [NOW]
    settings = Settings(_env_file=None, app_env="test")
    with TestClient(create_app(settings, clock=lambda: now[0], test_engine=sql_server)) as client:
        assert client.get("/api/v1/health/ready").status_code == 200
        assert client.get("/api/v1/cases").status_code == 401
        for user, expected in (
            ("collector-a", 1),
            ("collector-b", 1),
            ("supervisor-a", 3),
            ("auditor", 4),
        ):
            print(f"Checking case scope: {user}")
            headers = login(client, user)
            response = client.get("/api/v1/cases", headers=headers)
            assert response.status_code == 200, (
                f"{user}: {response.status_code}; inspect CI DB diagnostic"
            )
            assert len(response.json()["items"]) == expected
        auditor = login(client, "auditor")
        page = client.get("/api/v1/cases?limit=2", headers=auditor).json()
        assert len(page["items"]) == 2 and page["next_cursor"]
        next_page = client.get(
            "/api/v1/cases", headers=auditor, params={"limit": 2, "cursor": page["next_cursor"]}
        ).json()
        assert len(next_page["items"]) == 2 and next_page["next_cursor"] is None
        assert not {row["id"] for row in page["items"]} & {row["id"] for row in next_page["items"]}
        collector = login(client, "collector-a")
        other = fixture_id("case:smoke:0003")
        assert client.get(f"/api/v1/cases/{other}", headers=collector).status_code == 404
        admin = login(client, "platform-admin")
        assert client.get("/api/v1/cases", headers=admin).status_code == 403
        case_id = fixture_id("case:smoke:0001")
        result = client.get(
            f"/api/v1/cases/{case_id}/history", headers=collector, params={"as_of": NOW.isoformat()}
        )
        assert result.status_code == 200 and result.json()["snapshot"]["dpd"] == 45
        now[0] += timedelta(minutes=16)
        assert client.get("/api/v1/cases", headers=collector).status_code == 401

    # Filtered indexes and real FK/decimal behavior.
    with sessions.begin() as session:
        old = session.get(CaseRecord, case_id)
        account_id, snapshot_id = old.account_id, old.snapshot_id
        assert session.get(LoanSnapshot, snapshot_id).overdue_amount == Decimal("1500.00")
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(
            CaseRecord(
                id=uuid4(),
                account_id=account_id,
                snapshot_id=snapshot_id,
                opened_at=NOW.replace(tzinfo=None),
                status="OPEN",
            )
        )
        session.flush()
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(
            Assignment(
                id=uuid4(),
                case_id=case_id,
                collector_id=fixture_id("user:collector-a"),
                assigned_at=NOW.replace(tzinfo=None),
                reason="test",
            )
        )
        session.flush()

    with pytest.raises(IntegrityError), sessions.begin() as session:
        old = session.get(CaseRecord, case_id)
        old.snapshot_id = fixture_id("snapshot:smoke:0003")
        session.flush()

    instant = NOW.replace(tzinfo=None) + timedelta(hours=1)
    ctx = ChangeContext(instant, fixture_id("service:ci"), uuid4(), fixture_id("run:ci"))
    customer_id = fixture_id("customer:smoke:0001")
    with sessions.begin() as session:
        assert customer_change(
            session, ctx, customer_id, 1, display_name="Synthetic changed", preferred_language="ar"
        )
    with sessions() as session:
        assert customer_at(session, customer_id, instant).preferred_language == "ar"
        assert (
            customer_at(
                session, customer_id, instant - timedelta(microseconds=1)
            ).preferred_language
            == "en"
        )
    # Competing optimistic writers with separate connections and the same expected version.
    barrier = Barrier(2)
    race_time = instant + timedelta(seconds=1)

    def competing_writer(language: str) -> str:
        try:
            with sessions.begin() as session:
                barrier.wait(timeout=10)
                customer_change(
                    session,
                    ChangeContext(race_time, ctx.actor_id, uuid4(), ctx.run_id),
                    customer_id,
                    2,
                    display_name="Synthetic race",
                    preferred_language=language,
                )
            return "COMMITTED"
        except ChangeConflict:
            return "CONFLICT"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(competing_writer, ("fr", "en")))
    assert sorted(results) == ["COMMITTED", "CONFLICT"]
    with sessions() as session:
        assert customer_at(session, customer_id, race_time).preferred_language in {"fr", "en"}

    fact = VerifiedSnapshot(
        account_id, instant.date(), 2, None, Decimal("0.00"), Decimal("5000.00")
    )
    with pytest.raises(RuntimeError), sessions.begin() as session:
        assert apply_verified_snapshot(session, ctx, fact) == "CURED"
        raise RuntimeError("rollback")
    with sessions() as session:
        assert session.get(CaseRecord, case_id).status == "OPEN"
    with sessions.begin() as session:
        assert apply_verified_snapshot(session, ctx, fact) == "CURED"
    with sessions.begin() as session:
        assert apply_verified_snapshot(session, ctx, fact) == "DUPLICATE"
    with sessions() as session:
        assert session.get(CaseRecord, case_id).status == "CURED"
        assert (
            session.scalar(select(Assignment).where(Assignment.case_id == case_id)).ended_at
            == instant
        )

    # Forward-only migrations are intentional (no destructive rollback).
    with pytest.raises(RuntimeError, match="Forward-only"), sql_server.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
        cfg.attributes["connection"] = connection
        command.downgrade(cfg, "0003_cases")


def test_p2_staging_on_real_sql_server(sql_server):
    from io import BytesIO

    from app.modules.ingestion.files import read_manifest
    from app.modules.ingestion.models import JobRun, ReconResult, RejectRecord, StagingRow
    from app.modules.ingestion.staging import stage_file

    migration(sql_server, "head")
    root = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    sessions = sessionmaker(sql_server)
    ctx = ChangeContext(NOW.replace(tzinfo=None), fixture_id("service:ci"), uuid4())

    def stage(session, stem, **changes):
        with (root / f"{stem}.json").open("rb") as stream:
            manifest = read_manifest(stream)
        if changes:
            manifest = type(manifest).model_validate(manifest.model_dump(mode="json") | changes)
        return stage_file(
            session,
            ctx,
            manifest,
            BytesIO((root / f"{stem}.csv").read_bytes()),
            actual_name=manifest.file_name,
            reviewed_replay=bool(changes.get("supersedes_run_id")),
        )

    with sessions.begin() as session:
        rejected = stage(session, "payment-rejected")
    with sessions.begin() as session:
        active = stage(session, "payment-golden", supersedes_run_id=str(rejected))
    with sessions.begin() as session:
        assert stage(session, "payment-golden", supersedes_run_id=str(rejected)) == active
        assert session.get(JobRun, rejected).state == "NEEDS_REVIEW"
        assert session.get(JobRun, active).state == "RECONCILING"
        assert session.get(ReconResult, active).observed_total == Decimal("350.00")
        assert (
            len(session.scalars(select(StagingRow).where(StagingRow.run_id == active)).all()) == 4
        )
        assert (
            session.scalar(select(RejectRecord).where(RejectRecord.run_id == rejected)).ordinal == 4
        )


def test_p2_publication_lease_checkpoint_and_payment_facts_on_real_sql_server(sql_server):
    from io import BytesIO

    from app.modules.cases.models import Customer
    from app.modules.ingestion.files import read_manifest
    from app.modules.ingestion.models import FeedCheckpoint, FeedLease, PaymentFact
    from app.modules.ingestion.publication import acquire_lease, publish_run
    from app.modules.ingestion.staging import stage_file

    migration(sql_server, "head")
    root = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    sessions = sessionmaker(sql_server)
    owner = fixture_id("service:p2-publication")
    now = NOW.replace(tzinfo=None)
    with sessions.begin() as session:
        session.add(
            Team(id=fixture_id("team:DEMO-T1"), code="DEMO-T1", created_at=now, updated_at=now)
        )
        session.add(
            Customer(
                id=fixture_id("customer:DEMO-C-001"),
                source_system="SYNTHETIC",
                external_customer_id="DEMO-C-001",
                display_name="Synthetic Feed Customer",
                preferred_language="en",
            )
        )

    def manifest(stem):
        with (root / f"{stem}.json").open("rb") as stream:
            return read_manifest(stream)

    with sessions.begin() as session:
        afs = manifest("afs-golden")
        afs_run = stage_file(
            session,
            ChangeContext(now, owner, uuid4()),
            afs,
            BytesIO((root / "afs-golden.csv").read_bytes()),
            actual_name=afs.file_name,
        )
        token = acquire_lease(session, afs.feed_code, afs.source_system, owner, now)
        assert publish_run(session, ChangeContext(now, owner, uuid4()), afs_run, token) == 1

    with sessions.begin() as session:
        payments = manifest("payment-golden")
        payment_run = stage_file(
            session,
            ChangeContext(now, owner, uuid4()),
            payments,
            BytesIO((root / "payment-golden.csv").read_bytes()),
            actual_name=payments.file_name,
        )
        token = acquire_lease(session, payments.feed_code, payments.source_system, owner, now)
        assert publish_run(session, ChangeContext(now, owner, uuid4()), payment_run, token) == 3
        assert (
            session.scalar(
                select(FeedCheckpoint.sequence_no).where(FeedCheckpoint.feed_code == "AFS_ACCOUNTS")
            )
            == 1
        )
        assert (
            session.scalar(
                select(FeedCheckpoint.sequence_no).where(
                    FeedCheckpoint.feed_code == "PAYMENT_POSTINGS"
                )
            )
            == 1
        )
        assert session.scalar(select(func.count()).select_from(PaymentFact)) == 3
        assert (
            session.scalar(
                select(FeedLease.fencing_token).where(FeedLease.feed_code == "PAYMENT_POSTINGS")
            )
            == 1
        )

    with sessions.begin() as session:
        with pytest.raises(ChangeConflict, match="held by another worker"):
            acquire_lease(
                session, "PAYMENT_POSTINGS", "DEMO_PAYMENTS", fixture_id("service:other"), now
            )
