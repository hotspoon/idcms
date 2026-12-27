from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, exists, or_, select
from sqlalchemy.orm import Session

from app.modules.cases.history import account_at, customer_at
from app.modules.cases.lifecycle import snapshot_at
from app.modules.cases.models import Account, Assignment, CaseRecord, Customer, LoanSnapshot
from app.modules.cases.schemas import (
    CaseHistory,
    CaseSummary,
    HistoricalAccount,
    HistoricalCustomer,
    HistoricalSnapshot,
)
from app.modules.identity.models import RoleCode, Team
from app.modules.identity.schemas import Actor


def case_select(actor: Actor, now: datetime):
    active_assignment = and_(
        Assignment.case_id == CaseRecord.id,
        Assignment.ended_at.is_(None),
        Assignment.assigned_at <= now,
    )
    visible = []
    if RoleCode.AUDITOR in actor.roles:
        visible.append(True)
    if RoleCode.TEAM_SUPERVISOR in actor.roles:
        visible.append(Account.team_id.in_(actor.team_ids))
    if RoleCode.COLLECTOR in actor.roles:
        visible.append(
            and_(
                Account.team_id.in_(actor.team_ids),
                CaseRecord.status == "OPEN",
                exists(
                    select(Assignment.id).where(
                        active_assignment, Assignment.collector_id == actor.id
                    )
                ),
            )
        )
    return (
        select(
            CaseRecord,
            Account,
            Customer,
            LoanSnapshot,
            Team.code,
            case((exists(select(Assignment.id).where(active_assignment)), 1), else_=0).label(
                "assigned"
            ),
        )
        .join(Account, Account.id == CaseRecord.account_id)
        .join(Customer, Customer.id == Account.customer_id)
        .join(
            LoanSnapshot,
            and_(LoanSnapshot.id == CaseRecord.snapshot_id, LoanSnapshot.account_id == Account.id),
        )
        .join(Team, Team.id == Account.team_id)
        .where(
            or_(*visible) if visible else False,
            CaseRecord.opened_at <= now,
            LoanSnapshot.received_at <= now,
            LoanSnapshot.report_date
            <= now.replace(tzinfo=UTC).astimezone(ZoneInfo("Asia/Dubai")).date(),
        )
    )


def summarize(row) -> CaseSummary:
    case, account, customer, snapshot, team, assigned = row
    return CaseSummary(
        id=case.id,
        customer_ref="••••"
        + (customer.external_customer_id[-4:] if len(customer.external_customer_id) > 4 else ""),
        account_ref="••••"
        + (account.external_account_id[-4:] if len(account.external_account_id) > 4 else ""),
        team=team,
        status=case.status,
        report_date=snapshot.report_date,
        dpd=snapshot.dpd,
        overdue_amount=snapshot.overdue_amount,
        outstanding_amount=snapshot.outstanding_amount,
        currency=account.currency,
        preferred_language=customer.preferred_language,
        assigned=assigned,
        version=case.row_version,
    )


class CaseRepository:
    def __init__(self, session: Session, actor: Actor, now: datetime) -> None:
        self.session = session
        self.query = case_select(actor, now)

    def detail(self, case_id: UUID) -> CaseSummary | None:
        row = self.session.execute(self.query.where(CaseRecord.id == case_id)).one_or_none()
        return summarize(row) if row else None

    def page(self, limit: int, cursor: UUID | None, status: str | None):
        query = self.query
        if status:
            query = query.where(CaseRecord.status == status)
        if cursor:
            anchor = self.session.execute(query.where(CaseRecord.id == cursor)).one_or_none()
            if anchor is None:
                return None
            dpd = anchor[3].dpd
            query = query.where(
                or_(LoanSnapshot.dpd < dpd, and_(LoanSnapshot.dpd == dpd, CaseRecord.id > cursor))
            )
        rows = self.session.execute(
            query.order_by(LoanSnapshot.dpd.desc(), CaseRecord.id).limit(limit + 1)
        ).all()
        items = [summarize(row) for row in rows[:limit]]
        return items, items[-1].id if len(rows) > limit else None

    def history(self, case_id: UUID, instant: datetime) -> CaseHistory | None:
        # Authorize the case with PRESENT scope, never the historical team or assignment.
        row = self.session.execute(self.query.where(CaseRecord.id == case_id)).one_or_none()
        if row is None:
            return None
        account_id = row[1].id
        account = account_at(self.session, account_id, instant)
        customer = customer_at(self.session, account.customer_id, instant) if account else None
        team = self.session.get(Team, account.team_id) if account else None
        snapshot = snapshot_at(self.session, account_id, instant)
        return CaseHistory(
            case_id=case_id,
            as_of=instant.replace(tzinfo=UTC),
            account=HistoricalAccount(
                valid_from=account.valid_from_utc.replace(tzinfo=UTC),
                valid_to=account.valid_to_utc.replace(tzinfo=UTC) if account.valid_to_utc else None,
                team=team.code,
                status=account.status,
                product_code=account.product_code,
                currency=account.currency,
            )
            if account and team
            else None,
            customer=HistoricalCustomer(
                valid_from=customer.valid_from_utc.replace(tzinfo=UTC),
                valid_to=customer.valid_to_utc.replace(tzinfo=UTC)
                if customer.valid_to_utc
                else None,
                preferred_language=customer.preferred_language,
            )
            if customer
            else None,
            snapshot=HistoricalSnapshot(
                report_date=snapshot.report_date,
                source_revision=snapshot.source_revision,
                received_at=snapshot.received_at.replace(tzinfo=UTC),
                dpd=snapshot.dpd,
                overdue_amount=snapshot.overdue_amount,
                outstanding_amount=snapshot.outstanding_amount,
            )
            if snapshot
            else None,
        )
