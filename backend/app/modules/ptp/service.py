from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.ptp.models import PaymentMatch, PromiseToPay


class PtpConflict(ValueError):
    pass


def create_promise(
    session: Session,
    case_id: UUID,
    collector_id: UUID,
    amount: Decimal,
    due_date: date,
    now: datetime,
) -> PromiseToPay:
    if amount <= 0 or due_date < now.date():
        raise PtpConflict("invalid promise")
    active = session.scalar(
        select(PromiseToPay.id).where(
            PromiseToPay.case_id == case_id, PromiseToPay.status.in_(["PENDING", "ACTIVE"])
        )
    )
    if active:
        raise PtpConflict("case already has an active promise")
    row = PromiseToPay(
        id=uuid4(),
        case_id=case_id,
        collector_id=collector_id,
        amount_aed=amount,
        due_date=due_date,
        status="PENDING",
        created_at=now,
    )
    session.add(row)
    return row


def match_payment(
    session: Session, payment_id: UUID, promise_id: UUID, amount: Decimal, now: datetime
) -> PaymentMatch:
    if amount <= 0 or session.scalar(
        select(PaymentMatch.id).where(PaymentMatch.payment_id == payment_id)
    ):
        raise PtpConflict("duplicate or invalid payment")
    promise = session.get(PromiseToPay, promise_id)
    if promise is None or promise.status in {"CANCELLED", "BROKEN", "KEPT"}:
        raise PtpConflict("promise is not matchable")
    match = PaymentMatch(
        id=uuid4(),
        payment_id=payment_id,
        promise_id=promise_id,
        matched_amount_aed=amount,
        matched_at=now,
    )
    promise.status = "KEPT" if amount >= promise.amount_aed else "PARTIAL"
    session.add(match)
    return match
