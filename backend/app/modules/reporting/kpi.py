from collections.abc import Iterable, Sequence
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.cases.models import CaseRecord, LoanSnapshot
from app.modules.ptp.models import PromiseToPay


def cure_rate(rows: Iterable[tuple[str, str, str | None, Decimal | None]]) -> dict[str, int | str]:
    """Calculate cure rate only for accounts with known start and end snapshots."""

    known = [row for row in rows if row[2] is not None]
    numerator = sum(1 for _, _, segment, overdue in known if segment == "CURRENT" and overdue == 0)
    denominator = len(known)
    missing_end = sum(1 for _, _, segment, _ in rows if segment is None)
    return {
        "numerator": numerator,
        "denominator": denominator,
        "rate": format(Decimal(numerator) / denominator if denominator else Decimal("0"), ".4f"),
        "missing_end": missing_end,
    }


def roll_rate(
    rows: Iterable[tuple[str, str, str | None]], buckets: Sequence[str]
) -> dict[str, dict[str, int]]:
    """Return a complete start-to-end matrix, including UNKNOWN end snapshots."""

    result = {start: {end: 0 for end in [*buckets, "UNKNOWN"]} for start in buckets}
    for _, start, end in rows:
        if start not in result:
            continue
        result[start][end if end in buckets else "UNKNOWN"] += 1
    return result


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
