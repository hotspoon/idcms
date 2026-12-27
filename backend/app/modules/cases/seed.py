"""Create a small synthetic read-only case fixture; never modifies existing cases."""

import argparse
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.db import build_engine
from app.modules.audit.models import AuditEvent
from app.modules.cases.history_models import AccountHistory, CustomerHistory
from app.modules.cases.models import Account, Assignment, CaseRecord, Customer, LoanSnapshot
from app.modules.identity.models import AppUser, Team, TeamMember
from app.modules.identity.seed import fixture_id


def seed_cases(session: Session, now: datetime) -> bool:
    """Call in an explicit transaction; no existing identity or case is overwritten."""
    run_id = fixture_id("cases:smoke:v1")
    if session.scalar(
        select(AuditEvent.id).where(
            AuditEvent.action == "DEMO_CASES_CREATED", AuditEvent.entity_id == run_id
        )
    ):
        return False
    for username, team in (("collector-a", "TEAM-A"), ("collector-b", "TEAM-B")):
        user = session.get(AppUser, fixture_id(f"user:{username}"))
        team_id = fixture_id(f"team:{team}")
        member = session.get(TeamMember, (team_id, user.id)) if user else None
        team_row = session.get(Team, team_id)
        if (
            not user
            or not user.enabled
            or not member
            or not member.enabled
            or not team_row
            or not team_row.enabled
        ):
            raise ValueError(
                "Seed both collector-a and collector-b with enabled fixture teams first."
            )
    report_date = now.replace(tzinfo=UTC).astimezone(ZoneInfo("Asia/Dubai")).date()
    for number, team, collector, dpd, overdue in (
        (1, "TEAM-A", "collector-a", 45, "1500.00"),
        (2, "TEAM-A", None, 20, "450.00"),
        (3, "TEAM-B", "collector-b", 75, "3200.00"),
        (4, "TEAM-A", "collector-a", 0, "0.00"),
    ):
        key = f"{number:04}"
        customer_id, account_id, snapshot_id, case_id = (
            fixture_id(f"{kind}:smoke:{key}")
            for kind in ("customer", "account", "snapshot", "case")
        )
        closed = dpd == 0
        opened = now - timedelta(days=max(dpd, 30))
        session.add(
            Customer(
                id=customer_id,
                source_system="SYNTHETIC",
                external_customer_id=f"C-{key}",
                display_name=f"Synthetic customer {key}",
                preferred_language="en",
            )
        )
        session.flush()
        session.add(
            CustomerHistory(
                customer_id=customer_id,
                valid_from_utc=now,
                display_initial="S",
                preferred_language="en",
                change_run_id=run_id,
            )
        )
        session.add(
            Account(
                id=account_id,
                customer_id=customer_id,
                team_id=fixture_id(f"team:{team}"),
                source_system="SYNTHETIC",
                external_account_id=f"A-{key}",
                product_code="RETAIL_LOAN",
                status="ACTIVE",
            )
        )
        session.flush()
        session.add(
            AccountHistory(
                account_id=account_id,
                valid_from_utc=now,
                customer_id=customer_id,
                team_id=fixture_id(f"team:{team}"),
                product_code="RETAIL_LOAN",
                currency="AED",
                status="ACTIVE",
                change_run_id=run_id,
            )
        )
        session.add(
            LoanSnapshot(
                id=snapshot_id,
                account_id=account_id,
                report_date=report_date,
                source_revision=1,
                oldest_unpaid_due_date=report_date - timedelta(days=dpd) if dpd else None,
                overdue_amount=Decimal(overdue),
                outstanding_amount=Decimal("5000.00"),
                dpd=dpd,
                source_run_id=run_id,
                received_at=now,
                payload_hash=sha256(
                    f"{key}|{report_date}|{dpd}|{overdue}|5000.00".encode()
                ).hexdigest(),
            )
        )
        session.flush()
        session.add(
            CaseRecord(
                id=case_id,
                account_id=account_id,
                snapshot_id=snapshot_id,
                opened_at=opened,
                closed_at=now if closed else None,
                status="CURED" if closed else "OPEN",
            )
        )
        session.flush()
        if collector:
            session.add(
                Assignment(
                    id=fixture_id(f"assignment:smoke:{key}"),
                    case_id=case_id,
                    collector_id=fixture_id(f"user:{collector}"),
                    assigned_at=opened,
                    ended_at=now if closed else None,
                    reason="synthetic fixture",
                )
            )
    session.add(
        AuditEvent(
            id=uuid4(),
            occurred_at=now,
            actor_type="LOCAL_SEED",
            action="DEMO_CASES_CREATED",
            entity_type="CASE_FIXTURE",
            entity_id=run_id,
            outcome="SUCCESS",
            trace_id=uuid4(),
            reason="synthetic fixture",
        )
    )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    settings = Settings()
    if settings.database_url == "sqlite+pysqlite:///:memory:":
        parser.error("Select the persistent offline database and migrate first.")
    engine = build_engine(settings)
    try:
        with sessionmaker(engine).begin() as session:
            created = seed_cases(session, datetime.now(UTC).replace(tzinfo=None))
        print(
            "Four synthetic cases created."
            if created
            else "Synthetic cases already seeded; unchanged."
        )
    except (ValueError, SQLAlchemyError):
        parser.exit(
            1, "Case seed failed. Run migration and seed both collectors before retrying.\n"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
