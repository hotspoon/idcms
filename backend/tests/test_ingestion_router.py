from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.core import db
from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.modules.cases.models import Customer
from app.modules.identity.models import Team
from app.modules.identity.seed import seed_identity
from app.modules.identity.service import HASHER

PASSWORD = "synthetic-test-only-123"
NOW = datetime(2027, 1, 6, 8, tzinfo=UTC)
HEADERS = {"Origin": "http://127.0.0.1:5173", "X-IDCMS-CSRF": "1"}


@pytest.fixture
def operator_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(db, "PROJECT_ROOT", tmp_path.resolve())
    settings = Settings(_env_file=None, database_url="sqlite+pysqlite:///data/idcms.sqlite")
    engine = db.build_engine(settings, allow_create=True)
    cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    sessions = sessionmaker(engine)
    with sessions.begin() as session:
        seed_identity(session, "data-operator", HASHER.hash(PASSWORD), NOW.replace(tzinfo=None))
        seed_identity(session, "collector-a", HASHER.hash(PASSWORD), NOW.replace(tzinfo=None))
        session.add(
            Team(
                id=uuid4(),
                code="DEMO-T1",
                created_at=NOW.replace(tzinfo=None),
                updated_at=NOW.replace(tzinfo=None),
            )
        )
        session.add(
            Customer(
                id=uuid4(),
                source_system="SYNTHETIC",
                external_customer_id="DEMO-C-001",
                display_name="Synthetic Customer",
                preferred_language="en",
            )
        )
    try:
        with TestClient(create_app(settings, clock=lambda: NOW)) as client:
            yield client
    finally:
        engine.dispose()


def login(client: TestClient, username: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        headers=HEADERS,
        json={"username": username, "password": PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_operator_can_run_allowlisted_fixture_and_read_reconciliation(operator_app):
    client = operator_app
    operator = login(client, "data-operator")
    assert client.get("/api/v1/feeds", headers=operator).json() == []
    assert client.get("/api/v1/job-runs", headers=operator).json() == []
    assert (
        client.post(
            "/api/v1/feeds/AFS_ACCOUNTS/runs",
            headers=operator | {"Idempotency-Key": "fixture-afs-1"},
            json={"fixture": "afs-golden"},
        ).status_code
        == 202
    )
    runs = client.get("/api/v1/job-runs", headers=operator).json()
    assert len(runs) == 1 and runs[0]["state"] == "SUCCESS"
    detail = client.get(f"/api/v1/job-runs/{runs[0]['id']}", headers=operator)
    assert detail.status_code == 200 and detail.json()["observed_count"] == 1
    assert (
        client.get(f"/api/v1/job-runs/{runs[0]['id']}/rejects", headers=operator).json()["total"]
        == 0
    )


def test_operator_route_requires_role_and_idempotency_key(operator_app):
    client = operator_app
    collector = login(client, "collector-a")
    assert client.get("/api/v1/job-runs", headers=collector).status_code == 403
    operator = login(client, "data-operator")
    missing = client.post(
        "/api/v1/feeds/AFS_ACCOUNTS/runs",
        headers=operator,
        json={"fixture": "afs-golden"},
    )
    assert missing.status_code == 428


def test_operator_can_replay_reviewed_payment_fixture(operator_app):
    client = operator_app
    operator = login(client, "data-operator")
    afs = client.post(
        "/api/v1/feeds/AFS_ACCOUNTS/runs",
        headers=operator | {"Idempotency-Key": "replay-afs-1"},
        json={"fixture": "afs-golden"},
    )
    assert afs.status_code == 202
    rejected = client.post(
        "/api/v1/feeds/PAYMENT_POSTINGS/runs",
        headers=operator | {"Idempotency-Key": "replay-payment-1"},
        json={"fixture": "payment-rejected"},
    )
    assert rejected.status_code == 202
    parent_id = rejected.json()["id"]
    assert rejected.json()["state"] == "NEEDS_REVIEW"
    alerts = client.get("/api/v1/alerts", headers=operator)
    assert alerts.status_code == 200 and alerts.json()[0]["code"] == "RUN_NEEDS_REVIEW"
    replay = client.post(
        f"/api/v1/job-runs/{parent_id}/replay",
        headers=operator | {"Idempotency-Key": "replay-payment-correction-1"},
        json={"fixture": "payment-golden", "reason": "Corrected synthetic payment row"},
    )
    assert replay.status_code == 202
    assert replay.json()["state"] == "SUCCESS"


def test_reused_idempotency_key_with_different_fixture_is_rejected(operator_app):
    client = operator_app
    operator = login(client, "data-operator")
    headers = operator | {"Idempotency-Key": "same-operation-key"}
    first = client.post(
        "/api/v1/feeds/AFS_ACCOUNTS/runs",
        headers=headers,
        json={"fixture": "afs-golden"},
    )
    assert first.status_code == 202
    second = client.post(
        "/api/v1/feeds/PAYMENT_POSTINGS/runs",
        headers=headers,
        json={"fixture": "payment-golden"},
    )
    assert second.status_code == 409
