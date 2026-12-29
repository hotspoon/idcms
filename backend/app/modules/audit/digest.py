import hashlib
import json
from collections.abc import Iterable

from app.modules.audit.models import AuditEvent


def digest_events(events: Iterable[AuditEvent]) -> str:
    canonical = []
    for event in events:
        canonical.append(
            {
                "id": str(event.id),
                "occurred_at": event.occurred_at.isoformat(),
                "action": event.action,
                "entity_id": str(event.entity_id) if event.entity_id else None,
                "outcome": event.outcome,
            }
        )
    return hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
