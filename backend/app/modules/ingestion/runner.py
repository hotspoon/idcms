"""Trusted local orchestration for one allowlisted fixture run."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.cases.changes import ChangeContext
from app.modules.ingestion.models import JobRun, OperationalAlert
from app.modules.ingestion.publication import acquire_lease, publish_run
from app.modules.ingestion.staging import stage_file


def execute_fixture(
    session: Session,
    actor_id: UUID,
    now: datetime,
    manifest,
    source,
    *,
    actual_name: str,
    reviewed_replay: bool = False,
) -> UUID:
    ctx = ChangeContext(now, actor_id, uuid4())
    run_id = stage_file(
        session,
        ctx,
        manifest,
        source,
        actual_name=actual_name,
        reviewed_replay=reviewed_replay,
    )
    run = session.get(JobRun, run_id)
    assert run is not None
    if run.state == "NEEDS_REVIEW":
        session.add(
            OperationalAlert(
                id=uuid4(),
                run_id=run.id,
                severity="ERROR",
                code="RUN_NEEDS_REVIEW",
                message="Feed controls or row validation require operator review.",
                created_at=now,
            )
        )
    elif run.state == "RECONCILING":
        token = acquire_lease(session, run.feed_code, run.source_system, actor_id, now)
        publish_run(session, ctx, run_id, token)
    return run_id
