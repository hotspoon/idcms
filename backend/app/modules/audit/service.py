from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent


def append_auth_event(
    session: Session,
    *,
    now: datetime,
    trace_id: UUID,
    action: str,
    actor_id: UUID | None,
    session_id: UUID | None,
    outcome: str,
) -> None:
    """Append only safe identifiers; never include credentials or token digests."""
    session.add(
        AuditEvent(
            id=uuid4(),
            occurred_at=now,
            actor_type="USER" if actor_id else "ANONYMOUS",
            actor_id=actor_id,
            action=action,
            entity_type="AUTH_SESSION",
            entity_id=session_id,
            outcome=outcome,
            trace_id=trace_id,
        )
    )
