"""Internal change context; never constructed from an untrusted HTTP payload."""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent


@dataclass(frozen=True)
class ChangeContext:
    now: datetime  # UTC-naive, derived from the trusted application clock
    actor_id: UUID
    trace_id: UUID
    run_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.now.tzinfo is not None:
            raise ValueError("Change clock must be normalized to UTC")


class ChangeConflict(ValueError):
    pass


def record_change(
    session: Session,
    ctx: ChangeContext,
    action: str,
    entity_type: str,
    entity_id: UUID,
    before: dict | None,
    after: dict | None,
) -> None:
    """Only explicitly selected, masked fields enter audit; caller owns transaction."""
    session.add(
        AuditEvent(
            id=uuid4(),
            occurred_at=ctx.now,
            actor_type="SERVICE",
            actor_id=ctx.actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            outcome="SUCCESS",
            trace_id=ctx.trace_id,
            run_id=ctx.run_id,
            masked_before=json.dumps(before, default=str, sort_keys=True)
            if before is not None
            else None,
            masked_after=json.dumps(after, default=str, sort_keys=True)
            if after is not None
            else None,
        )
    )
