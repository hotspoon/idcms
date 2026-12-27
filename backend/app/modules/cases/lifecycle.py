"""Consume already verified facts inside a publisher transaction (P2 owns verification)."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.cases.changes import ChangeConflict, ChangeContext, record_change
from app.modules.cases.models import Account, Assignment, CaseRecord, LoanSnapshot

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("99999999999999999.99")


@dataclass(frozen=True)
class VerifiedSnapshot:
    account_id: UUID
    report_date: date
    source_revision: int
    oldest_unpaid_due_date: date | None
    overdue_amount: Decimal
    outstanding_amount: Decimal

    def validate(self, now: datetime) -> int:
        if self.source_revision < 1 or self.report_date > business_date(now):
            raise ValueError("Invalid revision or future report")
        for value in (self.overdue_amount, self.outstanding_amount):
            if (
                not isinstance(value, Decimal)
                or not value.is_finite()
                or not 0 <= value <= MAX_AMOUNT
                or value != value.quantize(CENT)
            ):
                raise ValueError("Invalid decimal amount")
        if self.overdue_amount == 0:
            return 0
        if self.oldest_unpaid_due_date is None or self.oldest_unpaid_due_date > self.report_date:
            raise ValueError("Invalid overdue due date")
        return (self.report_date - self.oldest_unpaid_due_date).days


def business_date(now: datetime) -> date:
    return now.replace(tzinfo=UTC).astimezone(ZoneInfo("Asia/Dubai")).date()


def snapshot_at(session: Session, account_id: UUID, instant: datetime) -> LoanSnapshot | None:
    return session.scalar(
        select(LoanSnapshot)
        .where(
            LoanSnapshot.account_id == account_id,
            LoanSnapshot.received_at <= instant,
            LoanSnapshot.report_date <= business_date(instant),
        )
        .order_by(LoanSnapshot.report_date.desc(), LoanSnapshot.source_revision.desc())
        .limit(1)
    )


def apply_verified_snapshot(session: Session, ctx: ChangeContext, fact: VerifiedSnapshot) -> str:
    """Append/replay facts and change case atomically. Do not call with staged/unverified input."""
    dpd = fact.validate(ctx.now)
    if ctx.run_id is None:
        raise ValueError("Verified publisher run ID required")
    account = session.get(Account, fact.account_id)
    if account is None:
        raise ValueError("Unknown account")
    existing = session.scalar(
        select(LoanSnapshot).where(
            LoanSnapshot.account_id == fact.account_id,
            LoanSnapshot.report_date == fact.report_date,
            LoanSnapshot.source_revision == fact.source_revision,
        )
    )
    if existing:
        if (
            existing.oldest_unpaid_due_date,
            existing.overdue_amount,
            existing.outstanding_amount,
            existing.dpd,
        ) != (fact.oldest_unpaid_due_date, fact.overdue_amount, fact.outstanding_amount, dpd):
            raise ChangeConflict("Conflicting source revision")
        return "DUPLICATE"

    # Account version is the common serialization point for publication and routing updates.
    expected_version = account.row_version
    locked = session.execute(
        update(Account)
        .where(
            Account.id == account.id,
            Account.row_version == expected_version,
        )
        .values(row_version=expected_version + 1)
    )
    if locked.rowcount != 1:
        raise ChangeConflict("Account changed; retry verified publication")
    latest = snapshot_at(session, account.id, ctx.now)
    future_receipt = session.scalar(
        select(LoanSnapshot.id)
        .where(
            LoanSnapshot.account_id == account.id,
            LoanSnapshot.received_at > ctx.now,
        )
        .limit(1)
    )
    if future_receipt is not None:
        raise ChangeConflict("Receipt clock moved backwards")
    payload = (
        f"{fact.report_date}|{fact.source_revision}|{fact.oldest_unpaid_due_date}|"
        f"{fact.overdue_amount:.2f}|{fact.outstanding_amount:.2f}|{dpd}"
    )
    snapshot = LoanSnapshot(
        id=uuid4(),
        account_id=account.id,
        report_date=fact.report_date,
        source_revision=fact.source_revision,
        oldest_unpaid_due_date=fact.oldest_unpaid_due_date,
        overdue_amount=fact.overdue_amount,
        outstanding_amount=fact.outstanding_amount,
        dpd=dpd,
        source_run_id=ctx.run_id,
        received_at=ctx.now,
        payload_hash=sha256(payload.encode()).hexdigest(),
    )
    session.add(snapshot)
    session.flush()
    record_change(
        session,
        ctx,
        "SNAPSHOT_APPENDED",
        "LOAN_SNAPSHOT",
        snapshot.id,
        None,
        {
            "account_id": account.id,
            "report_date": fact.report_date,
            "source_revision": fact.source_revision,
        },
    )
    if latest and (fact.report_date, fact.source_revision) <= (
        latest.report_date,
        latest.source_revision,
    ):
        return "HISTORICAL"

    case = session.scalar(
        select(CaseRecord).where(
            CaseRecord.account_id == account.id, CaseRecord.closed_at.is_(None)
        )
    )
    if case is None:
        if dpd < 1:
            return "NO_CASE"
        new_case = CaseRecord(
            id=uuid4(),
            account_id=account.id,
            snapshot_id=snapshot.id,
            opened_at=ctx.now,
            status="OPEN",
        )
        session.add(new_case)
        record_change(
            session,
            ctx,
            "CASE_OPENED",
            "CASE_RECORD",
            new_case.id,
            None,
            {"status": "OPEN", "snapshot_id": snapshot.id},
        )
        return "OPENED"

    if ctx.now < case.opened_at:
        raise ChangeConflict("Case clock moved backwards")
    before = {"snapshot_id": case.snapshot_id, "status": case.status}
    cured = fact.overdue_amount == 0
    after = {"snapshot_id": snapshot.id, "status": "CURED" if cured else "OPEN"}
    changed = session.execute(
        update(CaseRecord)
        .where(
            CaseRecord.id == case.id,
            CaseRecord.row_version == case.row_version,
            CaseRecord.closed_at.is_(None),
        )
        .values(**after, closed_at=ctx.now if cured else None, row_version=case.row_version + 1)
    )
    if changed.rowcount != 1:
        raise ChangeConflict("Case changed; retry")
    if cured:
        assignment = session.scalar(
            select(Assignment).where(
                Assignment.case_id == case.id,
                Assignment.ended_at.is_(None),
            )
        )
        if assignment:
            if ctx.now < assignment.assigned_at:
                raise ChangeConflict("Assignment clock moved backwards")
            ended = session.execute(
                update(Assignment)
                .where(
                    Assignment.id == assignment.id,
                    Assignment.ended_at.is_(None),
                )
                .values(ended_at=ctx.now)
            )
            if ended.rowcount != 1:
                raise ChangeConflict("Assignment changed; retry")
            record_change(
                session,
                ctx,
                "ASSIGNMENT_ENDED",
                "ASSIGNMENT",
                assignment.id,
                {"ended_at": None},
                {"ended_at": ctx.now, "reason": "CASE_CURED"},
            )
    record_change(
        session,
        ctx,
        "CASE_CURED" if cured else "CASE_SNAPSHOT_CHANGED",
        "CASE_RECORD",
        case.id,
        before,
        after,
    )
    return "CURED" if cured else "UPDATED"
