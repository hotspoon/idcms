"""Half-open histories. Internal publisher/admin boundary, no public mutation route."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.modules.cases.changes import ChangeConflict, ChangeContext, record_change
from app.modules.cases.history_models import AccountHistory, CustomerHistory, TeamMemberHistory
from app.modules.cases.models import Account, Customer
from app.modules.identity.models import Team, TeamMember


def at(model, instant: datetime, *keys):
    return select(model).where(
        *keys,
        model.valid_from_utc <= instant,
        or_(model.valid_to_utc.is_(None), model.valid_to_utc > instant),
    )


def customer_at(session: Session, customer_id: UUID, instant: datetime) -> CustomerHistory | None:
    return session.execute(
        at(CustomerHistory, instant, CustomerHistory.customer_id == customer_id)
    ).scalar_one_or_none()


def account_at(session: Session, account_id: UUID, instant: datetime) -> AccountHistory | None:
    return session.execute(
        at(AccountHistory, instant, AccountHistory.account_id == account_id)
    ).scalar_one_or_none()


def membership_at(
    session: Session, team_id: UUID, user_id: UUID, instant: datetime
) -> TeamMemberHistory | None:
    return session.execute(
        at(
            TeamMemberHistory,
            instant,
            TeamMemberHistory.team_id == team_id,
            TeamMemberHistory.user_id == user_id,
        )
    ).scalar_one_or_none()


def close_period(
    session: Session, model, ctx: ChangeContext, *keys, expected_start: datetime | None = None
) -> None:
    start = (
        expected_start
        if expected_start is not None
        else session.execute(
            select(model.valid_from_utc).where(*keys, model.valid_to_utc.is_(None))
        ).scalar_one_or_none()
    )
    if start is None or ctx.now <= start:
        raise ChangeConflict("Missing baseline or non-increasing effective time")
    result = session.execute(
        update(model)
        .where(
            *keys,
            model.valid_from_utc == start,
            model.valid_to_utc.is_(None),
        )
        .values(valid_to_utc=ctx.now)
    )
    if result.rowcount != 1:
        raise ChangeConflict("History changed concurrently")


def customer_change(
    session: Session,
    ctx: ChangeContext,
    customer_id: UUID,
    expected_version: int,
    *,
    display_name: str,
    preferred_language: str,
) -> bool:
    if not 1 <= len(display_name) <= 128 or not 1 <= len(preferred_language) <= 16:
        raise ValueError("Invalid customer fields")
    current = session.get(Customer, customer_id)
    if current is None or current.row_version != expected_version:
        raise ChangeConflict("Customer version changed")
    if current.display_name == display_name and current.preferred_language == preferred_language:
        return False
    before = {
        "display_initial": current.display_name[:1],
        "preferred_language": current.preferred_language,
    }
    after = {"display_initial": display_name[:1], "preferred_language": preferred_language}
    changed = session.execute(
        update(Customer)
        .where(
            Customer.id == customer_id,
            Customer.row_version == expected_version,
        )
        .values(
            display_name=display_name,
            preferred_language=preferred_language,
            row_version=expected_version + 1,
        )
    )
    if changed.rowcount != 1:
        raise ChangeConflict("Customer version changed")
    close_period(session, CustomerHistory, ctx, CustomerHistory.customer_id == customer_id)
    session.add(
        CustomerHistory(
            customer_id=customer_id, valid_from_utc=ctx.now, change_run_id=ctx.run_id, **after
        )
    )
    record_change(session, ctx, "CUSTOMER_CHANGED", "CUSTOMER", customer_id, before, after)
    return True


def account_change(
    session: Session,
    ctx: ChangeContext,
    account_id: UUID,
    expected_version: int,
    *,
    team_id: UUID,
    product_code: str,
    status: str,
) -> bool:
    if not 1 <= len(product_code) <= 32 or not 1 <= len(status) <= 32:
        raise ValueError("Invalid account fields")
    current = session.get(Account, account_id)
    team = session.get(Team, team_id)
    if current is None or current.row_version != expected_version or not team or not team.enabled:
        raise ChangeConflict("Account version or team changed")
    before = {
        "customer_id": current.customer_id,
        "team_id": current.team_id,
        "product_code": current.product_code,
        "currency": current.currency,
        "status": current.status,
    }
    after = {**before, "team_id": team_id, "product_code": product_code, "status": status}
    if before == after:
        return False
    changed = session.execute(
        update(Account)
        .where(
            Account.id == account_id,
            Account.row_version == expected_version,
        )
        .values(
            team_id=team_id,
            product_code=product_code,
            status=status,
            row_version=expected_version + 1,
        )
    )
    if changed.rowcount != 1:
        raise ChangeConflict("Account version changed")
    close_period(session, AccountHistory, ctx, AccountHistory.account_id == account_id)
    session.add(
        AccountHistory(
            account_id=account_id, valid_from_utc=ctx.now, change_run_id=ctx.run_id, **after
        )
    )
    record_change(session, ctx, "ACCOUNT_CHANGED", "ACCOUNT", account_id, before, after)
    return True


def membership_change(
    session: Session,
    ctx: ChangeContext,
    team_id: UUID,
    user_id: UUID,
    expected_from: datetime,
    *,
    enabled: bool,
) -> bool:
    member = session.get(TeamMember, (team_id, user_id))
    keys = (TeamMemberHistory.team_id == team_id, TeamMemberHistory.user_id == user_id)
    history = session.execute(
        select(TeamMemberHistory).where(
            *keys,
            TeamMemberHistory.valid_to_utc.is_(None),
        )
    ).scalar_one_or_none()
    if (
        member is None
        or history is None
        or history.valid_from_utc != expected_from
        or history.enabled != member.enabled
    ):
        raise ChangeConflict("Membership version changed")
    if member.enabled == enabled:
        return False
    previous = member.enabled
    close_period(session, TeamMemberHistory, ctx, *keys, expected_start=expected_from)
    member.enabled = enabled
    session.add(
        TeamMemberHistory(
            team_id=team_id,
            user_id=user_id,
            valid_from_utc=ctx.now,
            change_run_id=ctx.run_id,
            enabled=enabled,
        )
    )
    record_change(
        session,
        ctx,
        "TEAM_MEMBERSHIP_CHANGED",
        "TEAM_MEMBER",
        user_id,
        {"team_id": team_id, "enabled": previous},
        {"team_id": team_id, "enabled": enabled},
    )
    return True
