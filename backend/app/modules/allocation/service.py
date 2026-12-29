"""Deterministic, capacity-aware case allocation."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.cases.models import Assignment, CaseRecord
from app.modules.identity.models import AppUser


class AllocationConflict(ValueError):
    pass


def allocate(
    session: Session, case_id: UUID, collector_ids: list[UUID], now: datetime
) -> Assignment:
    case = session.scalar(select(CaseRecord).where(CaseRecord.id == case_id).with_for_update())
    if case is None or case.status != "OPEN":
        raise AllocationConflict("case is not open")
    if session.scalar(
        select(Assignment.id).where(Assignment.case_id == case_id, Assignment.ended_at.is_(None))
    ):
        raise AllocationConflict("case already assigned")
    candidates = session.scalars(
        select(AppUser)
        .where(AppUser.id.in_(collector_ids), AppUser.enabled.is_(True))
        .order_by(AppUser.id)
        .with_for_update()
    ).all()
    ranked = []
    for user in candidates:
        load = (
            session.scalar(
                select(func.count(Assignment.id)).where(
                    Assignment.collector_id == user.id, Assignment.ended_at.is_(None)
                )
            )
            or 0
        )
        if load < user.capacity:
            ranked.append((load, str(user.id), user))
    if not ranked:
        raise AllocationConflict("no eligible collector has capacity")
    user = min(ranked, key=lambda item: item[:2])[2]
    assignment = Assignment(
        id=uuid4(), case_id=case_id, collector_id=user.id, assigned_at=now, reason="rule allocation"
    )
    session.add(assignment)
    return assignment
