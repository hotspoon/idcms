from datetime import UTC, datetime
from pathlib import Path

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
from app.modules.cases.models import Assignment, CaseRecord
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
