"""Rule lifecycle and deterministic evaluation."""

import json
from datetime import datetime
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditEvent
from app.modules.rules.models import RuleVersion


class RuleConflict(ValueError):
    pass


def _hash(payload: dict[str, object]) -> tuple[str, str]:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return encoded, sha256(encoded.encode()).hexdigest()


def create_draft(
    session: Session, actor_id: UUID, rule_code: str, payload: dict[str, object], now: datetime
) -> RuleVersion:
    latest = (
        session.scalar(
            select(func.max(RuleVersion.version_no)).where(RuleVersion.rule_code == rule_code)
        )
        or 0
    )
    encoded, digest = _hash(payload)
    row = RuleVersion(
        id=uuid4(),
        rule_code=rule_code,
        version_no=latest + 1,
        state="DRAFT",
        payload_json=encoded,
        payload_hash=digest,
        created_by=actor_id,
    )
    session.add(row)
    return row


def submit(
    session: Session, actor_id: UUID, rule_id: UUID, expected_version: int, now: datetime
) -> RuleVersion:
    row = session.get(RuleVersion, rule_id)
    if row is None or row.row_version != expected_version or row.state != "DRAFT":
        raise RuleConflict("stale or invalid draft")
    row.state, row.submitted_by, row.row_version = "SUBMITTED", actor_id, row.row_version + 1
    _audit(session, actor_id, row, "RULE_SUBMITTED", now)
    return row


def approve(
    session: Session, actor_id: UUID, rule_id: UUID, expected_version: int, now: datetime
) -> RuleVersion:
    row = session.get(RuleVersion, rule_id)
    if row is None or row.row_version != expected_version or row.state != "SUBMITTED":
        raise RuleConflict("stale or invalid submission")
    if row.created_by == actor_id or row.submitted_by == actor_id:
        raise RuleConflict("self approval is forbidden")
    row.state, row.approved_by, row.approved_at, row.row_version = (
        "APPROVED",
        actor_id,
        now,
        row.row_version + 1,
    )
    _audit(session, actor_id, row, "RULE_APPROVED", now)
    return row


def activate(
    session: Session, actor_id: UUID, rule_id: UUID, effective_from: datetime, now: datetime
) -> RuleVersion:
    row = session.get(RuleVersion, rule_id)
    if row is None or row.state != "APPROVED" or row.approved_by == actor_id:
        raise RuleConflict("only an approved rule can be activated")
    active = session.scalars(
        select(RuleVersion).where(
            RuleVersion.rule_code == row.rule_code, RuleVersion.state == "ACTIVE"
        )
    ).all()
    for previous in active:
        previous.state, previous.effective_to, previous.row_version = (
            "APPROVED",
            effective_from,
            previous.row_version + 1,
        )
    row.state, row.effective_from, row.row_version = "ACTIVE", effective_from, row.row_version + 1
    _audit(session, actor_id, row, "RULE_ACTIVATED", now)
    return row


def evaluate(
    payload: dict[str, object], *, dpd: int, overdue_amount: int | float
) -> tuple[str, int]:
    """Evaluate only the structured operators supported by the contract."""
    buckets = payload.get("dpd_buckets")
    if not isinstance(buckets, list):
        raise RuleConflict("dpd_buckets is required")
    for item in buckets:
        if not isinstance(item, dict):
            raise RuleConflict("invalid bucket")
        minimum = item.get("min_dpd")
        maximum = item.get("max_dpd")
        if not isinstance(minimum, int) or (maximum is not None and not isinstance(maximum, int)):
            raise RuleConflict("invalid bucket bounds")
        if dpd >= minimum and (maximum is None or dpd <= maximum):
            segment = item.get("segment")
            score = item.get("score")
            if not isinstance(segment, str) or not isinstance(score, int):
                raise RuleConflict("invalid bucket output")
            return segment, score + (1 if float(overdue_amount) >= 1000 else 0)
    raise RuleConflict("no bucket matches")


def _audit(session: Session, actor_id: UUID, row: RuleVersion, action: str, now: datetime) -> None:
    session.add(
        AuditEvent(
            id=uuid4(),
            occurred_at=now,
            actor_type="USER",
            actor_id=actor_id,
            action=action,
            entity_type="RULE_VERSION",
            entity_id=row.id,
            outcome="SUCCESS",
            trace_id=uuid4(),
        )
    )
