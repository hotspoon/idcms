"""Atomic publication of a preflighted run into domain facts."""

import json
from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import literal, select
from sqlalchemy.orm import Session

from app.modules.cases.changes import ChangeConflict, ChangeContext, record_change
from app.modules.cases.models import Account, Customer
from app.modules.identity.models import Team
from app.modules.ingestion.contracts import FeedCode, PaymentRow
from app.modules.ingestion.models import (
    FeedCheckpoint,
    FeedLease,
    JobRun,
    PaymentFact,
    StagingRow,
)

LEASE_SECONDS = 120


def acquire_lease(
    session: Session,
    feed_code: str,
    source_system: str,
    owner_id: UUID,
    now,
) -> int:
    """Acquire or renew a feed lease and return its fencing token."""
    lease = session.execute(
        select(FeedLease)
        .where(FeedLease.feed_code == feed_code, FeedLease.source_system == source_system)
        .with_for_update()
    ).scalar_one_or_none()
    if lease is None:
        lease = FeedLease(
            feed_code=feed_code,
            source_system=source_system,
            owner_id=owner_id,
            fencing_token=1,
            expires_at=now + timedelta(seconds=LEASE_SECONDS),
        )
        session.add(lease)
        session.flush()
        return 1
    if lease.expires_at > now and lease.owner_id != owner_id:
        raise ChangeConflict("Feed lease is held by another worker")
    lease.owner_id = owner_id
    lease.fencing_token += 1
    lease.expires_at = now + timedelta(seconds=LEASE_SECONDS)
    session.flush()
    return lease.fencing_token


def _payload(row: StagingRow) -> dict:
    return json.loads(row.canonical_payload_json)


def _publish_afs(session: Session, run: JobRun, rows: list[StagingRow], ctx: ChangeContext) -> int:
    seen: dict[str, str] = {}
    published = 0
    for row in rows:
        payload = _payload(row)
        key = payload["external_account_id"]
        digest = row.payload_hash
        if key in seen:
            if seen[key] != digest:
                raise ChangeConflict("Conflicting account duplicate")
            continue
        seen[key] = digest
        customer = session.scalar(
            select(Customer).where(Customer.external_customer_id == payload["external_customer_id"])
        )
        team = session.scalar(
            select(Team).where(Team.code == payload["team_code"], Team.enabled == literal(1))
        )
        if customer is None or team is None:
            raise ChangeConflict("Account reference is unresolved")
        existing = session.scalar(
            select(Account).where(
                Account.source_system == run.source_system,
                Account.external_account_id == key,
            )
        )
        if existing is not None:
            if (existing.customer_id, existing.product_code, existing.team_id) != (
                customer.id,
                payload["product_code"],
                team.id,
            ):
                raise ChangeConflict("Conflicting published account")
            continue
        account = Account(
            id=uuid4(),
            customer_id=customer.id,
            team_id=team.id,
            source_system=run.source_system,
            external_account_id=key,
            product_code=payload["product_code"],
            currency=payload["currency"],
            status="ACTIVE",
        )
        session.add(account)
        session.flush()
        record_change(
            session,
            ctx,
            "ACCOUNT_PUBLISHED",
            "ACCOUNT",
            account.id,
            None,
            {"source_run_id": run.id},
        )
        published += 1
    return published


def _publish_payments(
    session: Session, run: JobRun, rows: list[StagingRow], ctx: ChangeContext
) -> int:
    seen: dict[str, str] = {}
    parsed: list[tuple[StagingRow, PaymentRow]] = []
    for row in rows:
        value = PaymentRow.model_validate(_payload(row))
        prior = seen.get(value.external_payment_id)
        if prior is not None:
            if prior != row.payload_hash:
                raise ChangeConflict("Conflicting payment duplicate")
            continue
        seen[value.external_payment_id] = row.payload_hash
        parsed.append((row, value))
    ids = {value.external_payment_id for _, value in parsed}
    for row, value in parsed:
        if (
            session.scalar(
                select(Account.id).where(Account.external_account_id == value.external_account_id)
            )
            is None
        ):
            raise ChangeConflict("Payment account reference is unresolved")
        if value.event_type == "REVERSAL" and value.reverses_external_payment_id not in ids:
            found = session.scalar(
                select(PaymentFact).where(
                    PaymentFact.source_system == run.source_system,
                    PaymentFact.external_payment_id == value.reverses_external_payment_id,
                )
            )
            if found is None:
                raise ChangeConflict("Reversal reference is unresolved")
        existing = session.scalar(
            select(PaymentFact).where(
                PaymentFact.source_system == run.source_system,
                PaymentFact.external_payment_id == value.external_payment_id,
            )
        )
        if existing is not None:
            if existing.payload_hash != row.payload_hash:
                raise ChangeConflict("Conflicting published payment")
            continue
        fact = PaymentFact(
            id=uuid4(),
            source_system=run.source_system,
            external_payment_id=value.external_payment_id,
            external_account_id=value.external_account_id,
            event_type=value.event_type,
            effective_at=value.effective_at_utc.replace(tzinfo=None),
            amount_signed_aed=value.amount_signed_aed,
            reverses_external_payment_id=value.reverses_external_payment_id,
            source_run_id=run.id,
            payload_hash=row.payload_hash,
        )
        session.add(fact)
        session.flush()
        record_change(
            session,
            ctx,
            "PAYMENT_PUBLISHED",
            "PAYMENT_FACT",
            fact.id,
            None,
            {"source_run_id": run.id},
        )
    return len(parsed)


def publish_run(session: Session, ctx: ChangeContext, run_id: UUID, fencing_token: int) -> int:
    """Publish a complete run and advance its checkpoint in one transaction."""
    run = session.execute(select(JobRun).where(JobRun.id == run_id).with_for_update()).scalar_one()
    ctx = replace(ctx, run_id=run.id)
    if run.state == "SUCCESS":
        return 0
    if run.state != "RECONCILING":
        raise ChangeConflict("Run is not ready for publication")
    lease = session.get(FeedLease, (run.feed_code, run.source_system))
    if (
        lease is None
        or lease.owner_id != ctx.actor_id
        or lease.fencing_token != fencing_token
        or lease.expires_at <= ctx.now
    ):
        raise ChangeConflict("Stale or missing feed lease")
    checkpoint = session.execute(
        select(FeedCheckpoint)
        .where(
            FeedCheckpoint.feed_code == run.feed_code,
            FeedCheckpoint.source_system == run.source_system,
        )
        .with_for_update()
    ).scalar_one_or_none()
    previous = checkpoint.sequence_no if checkpoint else 0
    if run.sequence_no != previous + 1:
        raise ChangeConflict("Non-contiguous feed sequence")
    run.state = "PUBLISHING"
    rows = list(
        session.scalars(
            select(StagingRow).where(StagingRow.run_id == run.id).order_by(StagingRow.ordinal)
        )
    )
    count = (
        _publish_afs(session, run, rows, ctx)
        if run.feed_code == FeedCode.AFS
        else _publish_payments(session, run, rows, ctx)
    )
    if checkpoint is None:
        checkpoint = FeedCheckpoint(
            feed_code=run.feed_code,
            source_system=run.source_system,
            sequence_no=run.sequence_no,
            run_id=run.id,
            updated_at=ctx.now,
        )
        session.add(checkpoint)
    else:
        checkpoint.sequence_no = run.sequence_no
        checkpoint.run_id = run.id
        checkpoint.updated_at = ctx.now
    run.state = "SUCCESS"
    run.ended_at = ctx.now
    run.row_version += 1
    record_change(
        session,
        ctx,
        "FEED_PUBLISHED",
        "JOB_RUN",
        run.id,
        {"state": "PUBLISHING"},
        {"state": "SUCCESS", "published_count": count},
    )
    session.flush()
    return count
