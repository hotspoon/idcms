from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.modules.approvals.models import ApprovalRequest


class ApprovalConflict(ValueError):
    pass


def request_settlement(
    session: Session, case_id: UUID, requested_by: UUID, amount: Decimal, now: datetime
) -> ApprovalRequest:
    if amount <= 0:
        raise ApprovalConflict("amount must be positive")
    row = ApprovalRequest(
        id=uuid4(),
        case_id=case_id,
        requested_by=requested_by,
        amount_aed=amount,
        status="PENDING",
        created_at=now,
    )
    session.add(row)
    return row


def decide(
    session: Session, request_id: UUID, officer_id: UUID, approve_request: bool, now: datetime
) -> ApprovalRequest:
    row = session.get(ApprovalRequest, request_id)
    if row is None or row.status != "PENDING" or row.requested_by == officer_id:
        raise ApprovalConflict("invalid or self approval")
    row.status = "APPROVED" if approve_request else "REJECTED"
    row.decided_by, row.decided_at = officer_id, now
    return row
