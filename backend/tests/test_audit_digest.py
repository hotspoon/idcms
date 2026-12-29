from datetime import datetime
from uuid import uuid4

from app.modules.audit.digest import digest_events, verify_digest
from app.modules.audit.models import AuditEvent


def event(action: str) -> AuditEvent:
    return AuditEvent(
        id=uuid4(),
        occurred_at=datetime(2027, 1, 10, 8),
        actor_type="USER",
        action=action,
        entity_type="CASE",
        outcome="SUCCESS",
        trace_id=uuid4(),
    )


def test_audit_digest_verifier_detects_reordering_and_mutation():
    events = [event("CASE_OPENED"), event("ASSIGNMENT_CREATED")]
    digest = digest_events(events)
    assert verify_digest(events, digest)
    assert not verify_digest(list(reversed(events)), digest)
    events[0].action = "CASE_CLOSED"
    assert not verify_digest(events, digest)
