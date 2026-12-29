from datetime import datetime, timedelta
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import PROJECT_ROOT
from app.modules.outbox.models import OutboxEvent
from app.modules.outbox.service import dispatch_once, enqueue


def test_outbox_retries_failure_and_marks_success_once(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'outbox.sqlite'}")
    with engine.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    sessions = sessionmaker(engine)
    now = datetime(2027, 1, 10, 8)
    event_id = uuid4()
    with sessions.begin() as session:
        event = enqueue(session, event_id, "CASE_OPENED", "CASE", uuid4(), {"synthetic": True}, now)
        assert event.id == event_id
    attempts = 0

    def sink(_event):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary sink failure")

    with sessions.begin() as session:
        assert dispatch_once(session, now, sink) == 0
        failed = session.get(OutboxEvent, event_id)
        assert failed.attempts == 1 and failed.delivered_at is None
    with sessions.begin() as session:
        assert dispatch_once(session, now + timedelta(minutes=1), sink) == 1
        delivered = session.get(OutboxEvent, event_id)
        assert delivered.delivered_at is not None and delivered.attempts == 2
    with sessions.begin() as session:
        assert dispatch_once(session, now + timedelta(minutes=2), sink) == 0
        assert session.scalar(select(OutboxEvent.attempts).where(OutboxEvent.id == event_id)) == 2
    engine.dispose()
