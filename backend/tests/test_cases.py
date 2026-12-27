from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core import db
from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.modules.audit.models import AuditEvent
from app.modules.cases.changes import ChangeConflict, ChangeContext
from app.modules.cases.history import (
    account_at,
    account_change,
    customer_at,
    customer_change,
    membership_at,
    membership_change,
)
from app.modules.cases.history_models import CustomerHistory
from app.modules.cases.lifecycle import VerifiedSnapshot, apply_verified_snapshot, snapshot_at
from app.modules.cases.models import Assignment, CaseRecord, Customer
from app.modules.cases.seed import seed_cases
from app.modules.identity.models import TeamMember
from app.modules.identity.seed import fixture_id, seed_identity
from app.modules.identity.service import HASHER

NOW = datetime(2027, 1, 4, 8, tzinfo=UTC)
PASSWORD = "synthetic-test-only-123"
HEADERS = {"Origin": "http://127.0.0.1:5173", "X-IDCMS-CSRF": "1"}


@pytest.fixture
def cases(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(db, "PROJECT_ROOT", tmp_path.resolve())
    settings = Settings(_env_file=None, database_url="sqlite+pysqlite:///data/idcms.sqlite")
    engine = db.build_engine(settings, allow_create=True)
    cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    sessions = sessionmaker(engine)
    with sessions.begin() as session:
        encoded = HASHER.hash(PASSWORD)
        for user in ("collector-a", "collector-b", "supervisor-a", "auditor", "platform-admin"):
            seed_identity(session, user, encoded, NOW.replace(tzinfo=None))
        assert seed_cases(session, NOW.replace(tzinfo=None))
        session.flush()
        assert not seed_cases(session, NOW.replace(tzinfo=None))
    try:
        with TestClient(create_app(settings, clock=lambda: NOW)) as client:
            yield client, sessions
    finally:
        engine.dispose()


def login(client, user):
    response = client.post(
        "/api/v1/auth/login", headers=HEADERS, json={"username": user, "password": PASSWORD}
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def case_id(number):
    return str(fixture_id(f"case:smoke:{number:04}"))


@pytest.mark.parametrize(
    ("user", "visible"),
    [
        ("collector-a", [1]),
        ("collector-b", [3]),
        ("supervisor-a", [1, 2, 4]),
        ("auditor", [3, 1, 2, 4]),
    ],
)
def test_scoped_list_and_detail(cases, user, visible):
    client, sessions = cases
    headers = {**login(client, user), "X-Role": "AUDITOR"}
    result = client.get("/api/v1/cases", headers=headers)
    assert result.status_code == 200
    assert [item["id"] for item in result.json()["items"]] == [case_id(n) for n in visible]
    for number in range(1, 5):
        result = client.get(f"/api/v1/cases/{case_id(number)}", headers=headers)
        assert result.status_code == (200 if number in visible else 404)
        if number in visible:
            assert result.json()["customer_ref"].startswith("••••")
            assert isinstance(result.json()["overdue_amount"], str)
            assert "Synthetic customer" not in result.text
    with sessions() as session:
        assert session.scalar(
            select(AuditEvent.id).where(
                AuditEvent.action == "CASE_LIST", AuditEvent.outcome == "SUCCESS"
            )
        )


def test_deny_and_pagination(cases):
    client, _ = cases
    assert client.get("/api/v1/cases").status_code == 401
    admin = login(client, "platform-admin")
    assert client.get("/api/v1/cases", headers=admin).status_code == 403
    auditor = login(client, "auditor")
    first = client.get("/api/v1/cases?limit=2", headers=auditor).json()
    assert [i["id"] for i in first["items"]] == [case_id(3), case_id(1)]
    second = client.get(
        "/api/v1/cases", params={"limit": 2, "cursor": first["next_cursor"]}, headers=auditor
    ).json()
    assert [i["id"] for i in second["items"]] == [case_id(2), case_id(4)]
    assert second["next_cursor"] is None
    collector = login(client, "collector-a")
    assert (
        client.get("/api/v1/cases", params={"cursor": case_id(3)}, headers=collector).status_code
        == 404
    )


def test_scope_rechecked_after_membership_and_assignment_change(cases):
    client, sessions = cases
    collector = login(client, "collector-a")
    with sessions.begin() as session:
        session.execute(
            update(Assignment)
            .where(Assignment.case_id == fixture_id("case:smoke:0001"))
            .values(ended_at=NOW.replace(tzinfo=None))
        )
    assert client.get("/api/v1/cases", headers=collector).json()["items"] == []
    supervisor = login(client, "supervisor-a")
    with sessions.begin() as session:
        session.execute(
            update(TeamMember)
            .where(TeamMember.user_id == fixture_id("user:supervisor-a"))
            .values(enabled=False)
        )
    assert client.get("/api/v1/cases", headers=supervisor).json()["items"] == []


def test_duplicate_active_case_and_assignment_rejected(cases):
    _, sessions = cases
    now = NOW.replace(tzinfo=None)
    with sessions.begin() as session:
        existing = session.get(CaseRecord, fixture_id("case:smoke:0001"))
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(
                CaseRecord(
                    id=fixture_id("duplicate:case"),
                    account_id=existing.account_id,
                    snapshot_id=existing.snapshot_id,
                    opened_at=now,
                    status="OPEN",
                )
            )
            session.flush()
        with pytest.raises(IntegrityError), session.begin_nested():
            session.add(
                Assignment(
                    id=fixture_id("duplicate:assignment"),
                    case_id=existing.id,
                    collector_id=fixture_id("user:collector-a"),
                    assigned_at=now,
                    reason="test only",
                )
            )
            session.flush()


def test_snapshot_must_belong_to_case_account(cases):
    _, sessions = cases
    with sessions.begin() as session:
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(
                update(CaseRecord)
                .where(CaseRecord.id == fixture_id("case:smoke:0001"))
                .values(snapshot_id=fixture_id("snapshot:smoke:0003"))
            )


def test_status_filter_and_denial_audit(cases):
    client, sessions = cases
    supervisor = login(client, "supervisor-a")
    result = client.get("/api/v1/cases?status=CURED", headers=supervisor)
    assert [row["id"] for row in result.json()["items"]] == [case_id(4)]
    denied = client.get(f"/api/v1/cases/{case_id(3)}", headers=supervisor)
    assert denied.status_code == 404
    with sessions() as session:
        entry = session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "CASE_READ", AuditEvent.outcome == "DENIED"
            )
        )
        assert str(entry.trace_id) == denied.headers["x-trace-id"]
        assert entry.masked_after is None


def context(instant):
    return ChangeContext(instant, fixture_id("service:test"), uuid4(), fixture_id("run:test"))


def test_effective_history_half_open_and_atomic(cases):
    _, sessions = cases
    start = NOW.replace(tzinfo=None)
    after = start + timedelta(minutes=1)
    customer_id = fixture_id("customer:smoke:0001")
    account_id = fixture_id("account:smoke:0001")
    team_a, team_b = fixture_id("team:TEAM-A"), fixture_id("team:TEAM-B")
    user = fixture_id("user:collector-a")
    with sessions.begin() as session:
        assert customer_change(
            session,
            context(after),
            customer_id,
            1,
            display_name="Synthetic updated",
            preferred_language="ar",
        )
        assert account_change(
            session,
            context(after),
            account_id,
            1,
            team_id=team_b,
            product_code="RETAIL_LOAN",
            status="ACTIVE",
        )
        assert membership_change(session, context(after), team_a, user, start, enabled=False)
    with sessions() as session:
        assert customer_at(session, customer_id, start - timedelta(microseconds=1)) is None
        assert (
            customer_at(session, customer_id, after - timedelta(microseconds=1)).preferred_language
            == "en"
        )
        assert customer_at(session, customer_id, after).preferred_language == "ar"
        assert account_at(session, account_id, start).team_id == team_a
        assert account_at(session, account_id, after).team_id == team_b
        assert membership_at(session, team_a, user, start).enabled
        assert not membership_at(session, team_a, user, after).enabled
        events = session.scalars(
            select(AuditEvent).where(
                AuditEvent.action.in_(
                    ["CUSTOMER_CHANGED", "ACCOUNT_CHANGED", "TEAM_MEMBERSHIP_CHANGED"]
                )
            )
        ).all()
        assert len(events) == 3
        assert all(event.masked_before and event.masked_after for event in events)
        assert not any("Synthetic updated" in event.masked_after for event in events)
    # Version conflict and non-increasing clock cannot leave an orphan update.
    with pytest.raises(ChangeConflict), sessions.begin() as session:
        customer_change(
            session,
            context(after),
            customer_id,
            2,
            display_name="Synthetic invalid",
            preferred_language="fr",
        )
    with pytest.raises(ChangeConflict), sessions.begin() as session:
        account_change(
            session,
            context(after + timedelta(minutes=1)),
            account_id,
            1,
            team_id=team_a,
            product_code="RETAIL_LOAN",
            status="ACTIVE",
        )
    with pytest.raises(ChangeConflict), sessions.begin() as session:
        membership_change(
            session, context(after + timedelta(minutes=1)), team_a, user, start, enabled=True
        )
    with sessions() as session:
        assert session.get(Customer, customer_id).preferred_language == "ar"
        assert session.get(Customer, customer_id).row_version == 2
        assert account_at(session, account_id, after).team_id == team_b
        assert not membership_at(session, team_a, user, after).enabled
    # An outer publisher failure rolls history, current record and audit back together.
    with pytest.raises(RuntimeError), sessions.begin() as session:
        customer_change(
            session,
            context(after + timedelta(minutes=1)),
            customer_id,
            2,
            display_name="Synthetic rollback",
            preferred_language="fr",
        )
        raise RuntimeError("rollback test")
    with sessions() as session:
        assert (
            customer_at(session, customer_id, after + timedelta(minutes=1)).preferred_language
            == "ar"
        )
        assert session.get(Customer, customer_id).row_version == 2


def test_current_scope_applies_to_history(cases):
    client, sessions = cases
    start = NOW.replace(tzinfo=None)
    after = start + timedelta(minutes=1)
    url = f"/api/v1/cases/{case_id(1)}/history"
    collector = login(client, "collector-a")
    result = client.get(url, params={"as_of": NOW.isoformat()}, headers=collector)
    assert result.status_code == 200
    assert result.json()["account"]["team"] == "TEAM-A"
    assert result.json()["customer"]["preferred_language"] == "en"
    assert result.json()["snapshot"]["dpd"] == 45
    prior = client.get(
        url, params={"as_of": (NOW - timedelta(days=1)).isoformat()}, headers=collector
    ).json()
    assert prior["account"] is None and prior["customer"] is None and prior["snapshot"] is None
    assert (
        client.get(url, params={"as_of": start.isoformat()}, headers=collector).status_code == 422
    )
    assert (
        client.get(
            url, params={"as_of": (NOW + timedelta(days=1)).isoformat()}, headers=collector
        ).status_code
        == 422
    )
    with sessions.begin() as session:
        membership_change(
            session,
            context(after),
            fixture_id("team:TEAM-A"),
            fixture_id("user:collector-a"),
            start,
            enabled=False,
        )
    client.app.state.auth_service.clock = lambda: NOW + timedelta(minutes=1)
    assert client.get(url, params={"as_of": NOW.isoformat()}, headers=collector).status_code == 404
    auditor = login(client, "auditor")
    assert client.get(url, params={"as_of": NOW.isoformat()}, headers=auditor).status_code == 200
    admin = login(client, "platform-admin")
    assert client.get(url, params={"as_of": NOW.isoformat()}, headers=admin).status_code == 403


def fact(day, revision, overdue, dpd=0):
    return VerifiedSnapshot(
        account_id=fixture_id("account:smoke:0001"),
        report_date=day,
        source_revision=revision,
        oldest_unpaid_due_date=day - timedelta(days=dpd) if Decimal(overdue) else None,
        overdue_amount=Decimal(overdue),
        outstanding_amount=Decimal("5000.00"),
    )


def test_snapshot_cure_reopen_and_replay(cases):
    client, sessions = cases
    start = NOW.replace(tzinfo=None)
    day = start.date()
    after = start + timedelta(minutes=1)
    cure = fact(day, 3, "0.00")
    old_case_id = fixture_id("case:smoke:0001")
    account_id = cure.account_id
    # Same-day arrears are review-needed, not cured.
    with sessions.begin() as session:
        assert apply_verified_snapshot(session, context(after), fact(day, 2, "50.00")) == "UPDATED"
    with sessions.begin() as session:
        assert (
            apply_verified_snapshot(session, context(after + timedelta(minutes=1)), cure) == "CURED"
        )
    with sessions.begin() as session:
        assert (
            apply_verified_snapshot(session, context(after + timedelta(minutes=2)), cure)
            == "DUPLICATE"
        )
    with sessions() as session:
        old = session.get(CaseRecord, old_case_id)
        assert old.status == "CURED" and old.closed_at == after + timedelta(minutes=1)
        assert (
            session.get(Assignment, fixture_id("assignment:smoke:0001")).ended_at == old.closed_at
        )
        assert snapshot_at(session, account_id, start).dpd == 45
        assert snapshot_at(session, account_id, after).dpd == 0
        assert snapshot_at(session, account_id, old.closed_at).overdue_amount == 0
    client.app.state.auth_service.clock = lambda: NOW + timedelta(minutes=3)
    collector = login(client, "collector-a")
    assert client.get(f"/api/v1/cases/{old_case_id}", headers=collector).status_code == 404
    supervisor = login(client, "supervisor-a")
    assert client.get(f"/api/v1/cases/{old_case_id}", headers=supervisor).status_code == 200
    # Historical revision never changes current state. Later delinquency opens another case.
    with sessions.begin() as session:
        assert (
            apply_verified_snapshot(
                session,
                context(after + timedelta(minutes=3)),
                fact(day - timedelta(days=1), 1, "200.00", 10),
            )
            == "HISTORICAL"
        )
        assert (
            apply_verified_snapshot(
                session, context(after + timedelta(minutes=4)), fact(day, 4, "200.00", 10)
            )
            == "OPENED"
        )
    with sessions() as session:
        records = session.scalars(
            select(CaseRecord).where(CaseRecord.account_id == account_id)
        ).all()
        assert len(records) == 2
        assert {r.status for r in records} == {"OPEN", "CURED"}
        assert next(r.id for r in records if r.status == "OPEN") != old_case_id
        assert (
            session.scalar(select(AuditEvent).where(AuditEvent.action == "CASE_CURED")).entity_id
            == old_case_id
        )
        assert session.scalar(select(AuditEvent).where(AuditEvent.action == "ASSIGNMENT_ENDED"))
        assert session.scalar(select(AuditEvent).where(AuditEvent.action == "CASE_OPENED"))
    with pytest.raises(ChangeConflict), sessions.begin() as session:
        apply_verified_snapshot(
            session, context(after + timedelta(minutes=5)), fact(day, 4, "999.00", 10)
        )


def test_snapshot_rollback_and_invalid_inputs(cases):
    _, sessions = cases
    start = NOW.replace(tzinfo=None)
    after = start + timedelta(minutes=1)
    account_id = fixture_id("account:smoke:0001")
    # The caller's transaction owns all changes, including audit and assignment.
    with pytest.raises(RuntimeError), sessions.begin() as session:
        apply_verified_snapshot(session, context(after), fact(start.date(), 2, "0.00"))
        raise RuntimeError("rollback")
    with sessions() as session:
        assert session.get(CaseRecord, fixture_id("case:smoke:0001")).status == "OPEN"
        assert session.get(Assignment, fixture_id("assignment:smoke:0001")).ended_at is None
        assert snapshot_at(session, account_id, after).source_revision == 1
        assert (
            session.scalar(select(AuditEvent.id).where(AuditEvent.action == "CASE_CURED")) is None
        )
    with pytest.raises(ValueError), sessions.begin() as session:
        apply_verified_snapshot(
            session, context(after), fact(start.date() + timedelta(days=1), 2, "0.00")
        )
    with pytest.raises(ValueError), sessions.begin() as session:
        apply_verified_snapshot(session, context(after), fact(start.date(), 2, "1.001", 1))


def test_history_constraints_and_backdate(cases):
    _, sessions = cases
    start = NOW.replace(tzinfo=None)
    customer_id = fixture_id("customer:smoke:0001")
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.add(
            CustomerHistory(
                customer_id=customer_id,
                valid_from_utc=start + timedelta(minutes=1),
                display_initial="S",
                preferred_language="en",
            )
        )
        session.flush()
    with pytest.raises(ChangeConflict), sessions.begin() as session:
        customer_change(
            session,
            context(start - timedelta(seconds=1)),
            customer_id,
            1,
            display_name="Synthetic backdate",
            preferred_language="ar",
        )
    with sessions() as session:
        assert session.get(Customer, customer_id).row_version == 1
        assert customer_at(session, customer_id, start).preferred_language == "en"


def test_mssql_case_query_uses_nullable_assignment_join():
    from sqlalchemy.dialects import mssql

    from app.modules.cases.repository import case_select
    from app.modules.identity.models import RoleCode
    from app.modules.identity.schemas import Actor

    actor = Actor(
        id=fixture_id("user:collector-a"),
        username="collector-a",
        roles=[RoleCode.COLLECTOR],
        team_ids=[fixture_id("team:TEAM-A")],
    )
    query = case_select(actor, NOW.replace(tzinfo=None)).limit(26)
    compiled = str(
        query.compile(dialect=mssql.dialect(), compile_kwargs={"render_postcompile": True})
    )
    assert "LEFT OUTER JOIN assignment ON" in compiled
    assert "assignment.ended_at IS NULL" in compiled
    assert "assignment.collector_id =" in compiled
    assert "assignment.id AS active_assignment_id" in compiled
    assert "CASE WHEN" not in compiled and "EXISTS" not in compiled
