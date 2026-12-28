import io
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.core.config import PROJECT_ROOT
from app.modules.audit.models import AuditEvent
from app.modules.cases.changes import ChangeContext
from app.modules.cases.models import LoanSnapshot
from app.modules.ingestion.files import FeedInputError, read_manifest
from app.modules.ingestion.models import JobRun, ReconResult, RejectRecord, StagingRow
from app.modules.ingestion.staging import stage_file

FIXTURES = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
NOW = datetime(2027, 1, 6, 8)


@pytest.fixture
def sessions(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'stage.sqlite'}")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    try:
        yield sessionmaker(engine)
    finally:
        engine.dispose()


def fixture_input(stem):
    with (FIXTURES / f"{stem}.json").open("rb") as source:
        manifest = read_manifest(source)
    return manifest, (FIXTURES / f"{stem}.csv").read_bytes()


def stage(session, stem, **changes):
    manifest, content = fixture_input(stem)
    if changes:
        # Revalidate modified fixture as validated source JSON.
        manifest = type(manifest).model_validate(manifest.model_dump(mode="json") | changes)
    ctx = ChangeContext(NOW, uuid4(), uuid4())
    return stage_file(
        session,
        ctx,
        manifest,
        io.BytesIO(content),
        actual_name=manifest.file_name,
        reviewed_replay=bool(changes.get("supersedes_run_id")),
    )


def test_stage_valid_and_exact_replay(sessions):
    with sessions.begin() as session:
        run = stage(session, "payment-golden")
    with sessions.begin() as session:
        assert stage(session, "payment-golden") == run
    with sessions() as session:
        assert session.get(JobRun, run).state == "RECONCILING"
        report = session.get(ReconResult, run)
        assert report.observed_total == Decimal("350.00")
        assert report.valid_count == 4
        assert session.scalar(select(func.count()).select_from(StagingRow)) == 4
        assert session.scalar(select(func.count()).select_from(AuditEvent)) == 1
        assert session.scalar(select(func.count()).select_from(LoanSnapshot)) == 0


def test_rejected_batch_and_corrected_replay(sessions):
    with sessions.begin() as session:
        failed = stage(session, "payment-rejected")
    with sessions.begin() as session:
        with pytest.raises(FeedInputError, match="REPLAY_PARENT_REQUIRED"):
            stage(session, "payment-golden")
    with sessions.begin() as session:
        corrected = stage(session, "payment-golden", supersedes_run_id=str(failed))
    with sessions() as session:
        assert session.get(JobRun, failed).state == "NEEDS_REVIEW"
        assert session.get(JobRun, corrected).parent_run_id == failed
        assert session.get(JobRun, corrected).state == "RECONCILING"
        reasons = session.scalars(select(RejectRecord)).all()
        assert len(reasons) == 1 and reasons[0].ordinal == 4
        assert reasons[0].code == "ROW_INVALID"


def test_stage_rollback_and_bad_hash(sessions):
    with pytest.raises(RuntimeError), sessions.begin() as session:
        stage(session, "payment-golden")
        raise RuntimeError("transaction rollback")
    manifest, content = fixture_input("payment-golden")
    with pytest.raises(FeedInputError, match="HASH_MISMATCH"), sessions.begin() as session:
        stage_file(
            session,
            ChangeContext(NOW, uuid4(), uuid4()),
            manifest,
            io.BytesIO(content + b"bad"),
            actual_name=manifest.file_name,
        )
    with sessions() as session:
        for model in (JobRun, ReconResult, StagingRow, RejectRecord, AuditEvent):
            assert session.scalar(select(func.count()).select_from(model)) == 0


def test_pending_window_and_inconsistent_replay(sessions):
    with sessions.begin() as session:
        stage(session, "payment-golden")
    with pytest.raises(FeedInputError, match="WINDOW_PENDING"), sessions.begin() as session:
        stage(session, "payment-rejected")
    manifest, content = fixture_input("payment-golden")
    with pytest.raises(FeedInputError, match="HASH_MISMATCH"), sessions.begin() as session:
        stage_file(
            session,
            ChangeContext(NOW, uuid4(), uuid4()),
            manifest,
            io.BytesIO(content + b"bad"),
            actual_name=manifest.file_name,
        )


def test_exact_large_control_total_and_chunked_staging(sessions):
    from hashlib import sha256

    manifest, content = fixture_input("payment-golden")
    header, first, *_ = content.splitlines()
    # Repeated rows still count in preflight, not as unique payment facts.
    row = first.replace(b"100.00", b"99999999999999999.99")
    content = b"\n".join([header, *([row] * 251)]) + b"\n"
    expected = Decimal("99999999999999999.99") * 251
    manifest = type(manifest).model_validate(
        manifest.model_dump(mode="json")
        | {
            "content_sha256": sha256(content).hexdigest(),
            "expected_row_count": 251,
            "expected_signed_amount_aed": format(expected, ".2f"),
        }
    )
    with sessions.begin() as session:
        run = stage_file(
            session,
            ChangeContext(NOW, uuid4(), uuid4()),
            manifest,
            io.BytesIO(content),
            actual_name=manifest.file_name,
        )
    with sessions() as session:
        report = session.get(ReconResult, run)
        assert report.observed_total == report.expected_total == expected
        assert session.get(JobRun, run).state == "RECONCILING"
        assert session.scalar(select(func.count()).select_from(StagingRow)) == 251
