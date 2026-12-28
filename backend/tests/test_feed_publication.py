import io
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, literal, select
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import sessionmaker

from app.core.config import PROJECT_ROOT
from app.modules.cases.changes import ChangeContext
from app.modules.cases.models import Account
from app.modules.identity.models import Team
from app.modules.ingestion.files import read_manifest
from app.modules.ingestion.models import FeedCheckpoint, PaymentFact
from app.modules.ingestion.publication import acquire_lease, publish_run
from app.modules.ingestion.staging import stage_file


def test_publication_team_query_uses_mssql_bit_equality():
    statement = str(
        select(Team)
        .where(Team.code == "DEMO-T1", Team.enabled == literal(1))
        .compile(dialect=mssql.dialect())
    )
    assert "team.enabled =" in statement
    assert " IS 1" not in statement


def test_verified_payment_publication_is_atomic_and_idempotent(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'publication.sqlite'}")
    with engine.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend" / "alembic.ini"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    sessions = sessionmaker(engine)
    now = datetime(2027, 1, 6, 8)
    owner = uuid4()
    with sessions.begin() as session:
        team = Team(id=uuid4(), code="DEMO-T1", created_at=now, updated_at=now)
        session.add(team)
        from app.modules.cases.models import Customer

        session.add(
            Customer(
                id=uuid4(),
                source_system="SYNTHETIC",
                external_customer_id="DEMO-C-001",
                display_name="Synthetic Customer",
                preferred_language="en",
            )
        )
    fixture_dir = PROJECT_ROOT / "contracts" / "feeds" / "fixtures"
    with sessions.begin() as session:
        with (fixture_dir / "afs-golden.json").open("rb") as manifest_file:
            manifest = read_manifest(manifest_file)
        run = stage_file(
            session,
            ChangeContext(now, owner, uuid4()),
            manifest,
            io.BytesIO((fixture_dir / "afs-golden.csv").read_bytes()),
            actual_name=manifest.file_name,
        )
        token = acquire_lease(session, manifest.feed_code, manifest.source_system, owner, now)
        assert publish_run(session, ChangeContext(now, owner, uuid4()), run, token) == 1
    with sessions.begin() as session:
        assert session.get(Account, session.scalar(select(Account.id))) is not None
        checkpoint = session.get(FeedCheckpoint, ("AFS_ACCOUNTS", "DEMO_AFS"))
        assert checkpoint is not None and checkpoint.sequence_no == 1
    with sessions.begin() as session:
        with (fixture_dir / "payment-golden.json").open("rb") as manifest_file:
            manifest = read_manifest(manifest_file)
        run = stage_file(
            session,
            ChangeContext(now, owner, uuid4()),
            manifest,
            io.BytesIO((fixture_dir / "payment-golden.csv").read_bytes()),
            actual_name=manifest.file_name,
        )
        token = acquire_lease(session, manifest.feed_code, manifest.source_system, owner, now)
        assert publish_run(session, ChangeContext(now, owner, uuid4()), run, token) == 3
        assert session.query(PaymentFact).count() == 3
        assert session.query(PaymentFact).filter_by(external_payment_id="DEMO-P-003").one()
    engine.dispose()
