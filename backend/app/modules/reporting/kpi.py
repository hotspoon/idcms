from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.cases.models import CaseRecord, LoanSnapshot
from app.modules.ptp.models import PromiseToPay


def golden_kpis(session: Session) -> dict[str, str | int]:
    open_cases = (
        session.scalar(select(func.count(CaseRecord.id)).where(CaseRecord.status == "OPEN")) or 0
    )
    overdue = session.scalar(
        select(func.coalesce(func.sum(LoanSnapshot.overdue_amount), 0))
        .join(CaseRecord, CaseRecord.snapshot_id == LoanSnapshot.id)
        .where(CaseRecord.status == "OPEN")
    ) or Decimal("0")
    kept = (
        session.scalar(select(func.count(PromiseToPay.id)).where(PromiseToPay.status == "KEPT"))
        or 0
    )
    return {
        "open_cases": int(open_cases),
        "overdue_aed": format(Decimal(overdue), ".2f"),
        "ptp_kept": int(kept),
    }
