import json
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.outbox.models import OutboxEvent


def enqueue(
    session: Session,
    event_id: UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID,
    payload: dict[str, object],
    now: datetime,
) -> OutboxEvent:
    existing = session.get(OutboxEvent, event_id)
    if existing is not None:
        return existing
    event = OutboxEvent(
        id=event_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
        available_at=now,
    )
    session.add(event)
    return event


def dispatch_once(
    session: Session,
    now: datetime,
    sink: Callable[[OutboxEvent], None],
    limit: int = 50,
) -> int:
    events = session.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.delivered_at.is_(None), OutboxEvent.available_at <= now)
        .order_by(OutboxEvent.available_at, OutboxEvent.id)
        .limit(limit)
        .with_for_update()
    ).all()
    delivered = 0
    for event in events:
        try:
            sink(event)
        except Exception as error:
            event.attempts += 1
            event.last_error = type(error).__name__[:256]
        else:
            event.attempts += 1
            event.delivered_at = now
            event.last_error = None
            delivered += 1
    return delivered
