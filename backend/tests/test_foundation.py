import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app


def test_health_with_real_local_sqlite() -> None:
    with TestClient(create_app(Settings(_env_file=None))) as client:
        for path in ("live", "ready"):
            response = client.get(f"/api/v1/health/{path}")
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}


def test_liveness_does_not_check_database() -> None:
    def unavailable() -> bool:
        raise OperationalError("SECRET SQL", {}, Exception("SECRET DETAIL"))

    with TestClient(create_app(Settings(_env_file=None), unavailable)) as client:
        assert client.get("/api/v1/health/live").status_code == 200
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        assert response.headers["content-type"] == "application/problem+json"
        assert response.json()["code"] == "NOT_READY"
        assert response.json()["trace_id"]
        assert "SECRET" not in response.text


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("DB_PROFILE", "mssql"),
        ("DATABASE_URL", "mssql+pyodbc://example.invalid"),
        ("SOURCE_PROFILE", "oracle"),
        ("DEMO_DATA_ONLY", "false"),
        ("ALLOW_CLOUD_INTEGRATION", "true"),
        ("ENABLE_BACKGROUND_JOBS", "true"),
        ("BUSINESS_TZ", "UTC"),
        ("APP_ENV", "demo"),
        ("SECRET_PROVIDER", "vault"),
    ],
)
def test_rejects_unsupported_settings(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_unimplemented_business_or_schema_endpoints() -> None:
    with TestClient(create_app(Settings(_env_file=None))) as client:
        for path in ("/api/v1/rules", "/docs", "/openapi.json"):
            response = client.get(path)
            assert response.status_code == 404
            assert response.headers["content-type"] == "application/problem+json"


def test_openapi_describes_implemented_routes() -> None:
    schema = create_app().openapi()
    assert set(schema["paths"]) == {
        "/api/v1/health/live",
        "/api/v1/health/ready",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/me",
        "/api/v1/cases",
        "/api/v1/cases/{case_id}",
        "/api/v1/cases/{case_id}/history",
        "/api/v1/feeds",
        "/api/v1/job-runs",
        "/api/v1/job-runs/{run_id}",
        "/api/v1/job-runs/{run_id}/rejects",
        "/api/v1/feeds/{feed_code}/runs",
        "/api/v1/job-runs/{run_id}/replay",
        "/api/v1/alerts",
        "/api/v1/rule-versions",
        "/api/v1/rule-versions/{rule_id}/submit",
        "/api/v1/rule-versions/{rule_id}/approve",
        "/api/v1/rule-versions/{rule_id}/activate",
        "/api/v1/allocation/{case_id}",
        "/api/v1/cases/{case_id}/ptp",
        "/api/v1/ptp/{promise_id}/match",
        "/api/v1/settlement-requests",
        "/api/v1/settlement-requests/{request_id}/decide",
    }
    assert schema == json.loads((PROJECT_ROOT / "contracts/openapi.json").read_text())


def test_environment_example() -> None:
    settings = Settings(_env_file=PROJECT_ROOT / ".env.example")
    assert settings.demo_data_only
    assert not settings.allow_cloud_integration


def test_false_readiness() -> None:
    with TestClient(create_app(Settings(_env_file=None), lambda: False)) as client:
        assert client.get("/api/v1/health/ready").status_code == 503


def test_engine_injection_rejected_outside_test_mode() -> None:
    from sqlalchemy import create_engine

    engine = create_engine("sqlite://")
    try:
        with pytest.raises(ValueError, match="explicit test mode"):
            with TestClient(create_app(Settings(_env_file=None), test_engine=engine)):
                pass
    finally:
        engine.dispose()


def test_engine_injection_checks_revision_in_test_mode() -> None:
    from sqlalchemy import create_engine

    engine = create_engine("sqlite://")
    try:
        with TestClient(
            create_app(Settings(_env_file=None, app_env="test"), test_engine=engine)
        ) as client:
            assert client.get("/api/v1/health/live").status_code == 200
            assert client.get("/api/v1/health/ready").status_code == 503
    finally:
        engine.dispose()
