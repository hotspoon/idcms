from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from app.core import db
from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.modules.audit.models import AuditEvent
from app.modules.identity.models import AppUser, AuthSession, Team
from app.modules.identity.seed import fixture_id, seed_identity
from app.modules.identity.service import HASHER, digest

FILE_URL = "sqlite+pysqlite:///data/idcms.sqlite"
HEADERS = {"Origin": "http://127.0.0.1:5173", "X-IDCMS-CSRF": "1"}
PASSWORD = "synthetic-test-only-123"
START = datetime(2027, 1, 4, 8, tzinfo=UTC)


@pytest.fixture
def local_auth(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator:
    monkeypatch.setattr(db, "PROJECT_ROOT", tmp_path.resolve())
    settings = Settings(_env_file=None, database_url=FILE_URL)
    engine = db.build_engine(settings, allow_create=True)
    cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0001_identity")
        command.upgrade(cfg, "head")
    sessions = sessionmaker(engine)
    with sessions.begin() as session:
        assert seed_identity(
            session, "collector-a", HASHER.hash(PASSWORD), START.replace(tzinfo=None)
        )
        assert not seed_identity(
            session, "collector-a", HASHER.hash("no-change"), START.replace(tzinfo=None)
        )
        assert seed_identity(
            session, "platform-admin", HASHER.hash(PASSWORD), START.replace(tzinfo=None)
        )
    now = [START]
    try:
        with TestClient(create_app(settings, clock=lambda: now[0])) as client:
            yield client, sessions, now
    finally:
        engine.dispose()


def login(client: TestClient, username: str = "collector-a", password: str = PASSWORD):
    return client.post(
        "/api/v1/auth/login", headers=HEADERS, json={"username": username, "password": password}
    )


def auth(access: str) -> dict:
    return {"Authorization": f"Bearer {access}"}


def test_login_persists_digests_and_scope(local_auth) -> None:
    client, sessions, _ = local_auth
    response = login(client)
    assert response.status_code == 200
    access = response.json()["access_token"]
    refresh = client.cookies.get("idcms_refresh")
    assert refresh and refresh != access
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=strict" in response.headers["set-cookie"]
    assert response.headers["cache-control"] == "no-store"
    assert "refresh" not in response.json()
    result = client.get("/api/v1/me", headers={**auth(access), "X-Role": "PLATFORM_ADMIN"})
    assert result.status_code == 200
    assert result.json()["roles"] == ["COLLECTOR"]
    assert result.json()["team_ids"] == [str(fixture_id("team:TEAM-A"))]
    with sessions() as session:
        entry = session.scalar(select(AuthSession))
        assert entry.access_hash == digest(access) and entry.refresh_hash == digest(refresh)
        assert entry.access_hash != access and entry.refresh_hash != refresh
        user = session.get(AppUser, fixture_id("user:collector-a"))
        assert user.password_hash.startswith("$argon2id$")
        assert HASHER.verify(user.password_hash, PASSWORD)
        assert (
            session.scalar(select(AuditEvent).where(AuditEvent.action == "LOGIN")).outcome
            == "SUCCESS"
        )


def test_invalid_login_and_validation_do_not_leak(local_auth) -> None:
    client, sessions, _ = local_auth
    a = login(client, "does-not-exist")
    b = login(client, password="invalid")
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"] == b.json()["detail"]
    invalid = client.post(
        "/api/v1/auth/login",
        headers=HEADERS,
        json={"username": "collector-a", "password": "sensitive" * 30},
    )
    assert invalid.status_code == 422
    assert "sensitive" not in invalid.text
    with sessions() as session:
        denied = session.scalars(select(AuditEvent).where(AuditEvent.outcome == "DENIED")).all()
        assert len(denied) == 2
        assert all(event.actor_id is None and event.masked_after is None for event in denied)


def test_missing_invalid_token_and_csrf(local_auth) -> None:
    client, _, _ = local_auth
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers=auth("x" * 43)).status_code == 401
    for path in ("login", "refresh", "logout"):
        response = client.post(
            f"/api/v1/auth/{path}",
            headers={"Origin": "https://example.invalid", "X-IDCMS-CSRF": "1"},
            json={"username": "collector-a", "password": PASSWORD},
        )
        assert response.status_code == 403
    assert (
        client.post("/api/v1/auth/refresh", headers={"Origin": HEADERS["Origin"]}).status_code
        == 403
    )


def test_rotation_expiry_replay_and_logout(local_auth) -> None:
    client, _, now = local_auth
    first = login(client).json()["access_token"]
    old_refresh = client.cookies.get("idcms_refresh")
    now[0] += timedelta(minutes=15)
    assert client.get("/api/v1/me", headers=auth(first)).status_code == 401
    rotated = client.post("/api/v1/auth/refresh", headers=HEADERS)
    assert rotated.status_code == 200
    second = rotated.json()["access_token"]
    assert second != first
    assert client.get("/api/v1/me", headers=auth(second)).status_code == 200
    assert client.cookies.get("idcms_refresh") != old_refresh
    # Replay old refresh via another client without replacing the current cookie.
    with TestClient(client.app) as replay:
        replay.cookies.set("idcms_refresh", old_refresh, path="/api/v1/auth")
        assert replay.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401
    assert (
        client.post("/api/v1/auth/logout", headers={**HEADERS, **auth(second)}).status_code == 204
    )
    assert client.get("/api/v1/me", headers=auth(second)).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401


def test_absolute_refresh_expiry_and_fresh_scope(local_auth) -> None:
    client, sessions, now = local_auth
    first = login(client).json()["access_token"]
    with sessions.begin() as session:
        session.execute(update(Team).where(Team.code == "TEAM-A").values(enabled=False))
    assert client.get("/api/v1/me", headers=auth(first)).json()["team_ids"] == []
    now[0] += timedelta(hours=8)
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401
    admin = login(client, "platform-admin").json()["access_token"]
    actor = client.get("/api/v1/me", headers=auth(admin)).json()
    assert actor["roles"] == ["PLATFORM_ADMIN"] and actor["team_ids"] == []
    with sessions.begin() as session:
        session.execute(
            update(AppUser).where(AppUser.username == "platform-admin").values(enabled=False)
        )
    assert client.get("/api/v1/me", headers=auth(admin)).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401


def test_refresh_invalidates_access_immediately_and_stale_rotation(local_auth) -> None:
    from app.modules.identity.repository import IdentityRepository

    client, sessions, now = local_auth
    first = login(client).json()["access_token"]
    refresh = client.cookies.get("idcms_refresh")
    instant = now[0].replace(tzinfo=None)
    with sessions() as session:
        stale = IdentityRepository(session).by_refresh(digest(refresh), instant)
        assert stale is not None
    rotated = client.post("/api/v1/auth/refresh", headers=HEADERS)
    assert rotated.status_code == 200
    access = rotated.json()["access_token"]
    assert client.get("/api/v1/me", headers=auth(first)).status_code == 401
    with sessions.begin() as session:
        repo = IdentityRepository(session)
        assert not repo.rotate(
            stale,
            digest("new-access"),
            digest("new-refresh"),
            instant + timedelta(minutes=12),
            instant,
        )
        assert repo.revoke(stale, instant)
    assert client.get("/api/v1/me", headers=auth(access)).status_code == 401


def test_denied_login_audit_trace_matches_response(local_auth) -> None:
    client, sessions, _ = local_auth
    response = login(client, password="not-valid")
    assert response.status_code == 401
    with sessions() as session:
        event = session.scalar(select(AuditEvent).where(AuditEvent.outcome == "DENIED"))
        assert str(event.trace_id) == response.json()["trace_id"] == response.headers["x-trace-id"]


def test_persistent_readiness_requires_latest_revision(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(db, "PROJECT_ROOT", tmp_path.resolve())
    settings = Settings(_env_file=None, database_url=FILE_URL)
    engine = db.build_engine(settings, allow_create=True)
    cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
    try:
        with engine.begin() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "0001_identity")
            connection.execute(
                AppUser.__table__.insert(),
                {
                    "id": fixture_id("legacy"),
                    "username": "legacy-fixture",
                    "external_subject": "fixture:legacy",
                    "created_at": START.replace(tzinfo=None),
                    "updated_at": START.replace(tzinfo=None),
                },
            )
        with TestClient(create_app(settings)) as client:
            assert client.get("/api/v1/health/live").status_code == 200
            assert client.get("/api/v1/health/ready").status_code == 503
        with engine.begin() as connection:
            cfg.attributes["connection"] = connection
            command.upgrade(cfg, "head")
            assert (
                connection.execute(select(AppUser.__table__.c.username)).scalar_one()
                == "legacy-fixture"
            )
        with TestClient(create_app(settings)) as client:
            assert client.get("/api/v1/health/ready").status_code == 200
    finally:
        engine.dispose()


def test_mssql_active_membership_uses_bit_equality():
    from sqlalchemy.dialects import mssql

    from app.modules.identity.repository import active_team_query

    statement = str(
        active_team_query(fixture_id("user:collector-a")).compile(dialect=mssql.dialect())
    )
    assert "team_member.enabled = 1" in statement
    assert "team.enabled = 1" in statement
    assert " IS 1" not in statement
