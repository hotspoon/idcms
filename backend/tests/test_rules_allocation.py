from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.config import PROJECT_ROOT
from app.modules.allocation.service import allocate
from app.modules.cases.models import Account, Assignment, CaseRecord, Customer, LoanSnapshot
from app.modules.identity.models import AppUser, Team
from app.modules.rules.service import approve, create_draft, evaluate, submit


def sessions(tmp_path: Path):
    engine = create_engine(f"sqlite:///{tmp_path / 'rules.sqlite'}")
    with engine.begin() as connection:
        cfg = Config(str(PROJECT_ROOT / "backend/alembic.ini"))
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
    return engine, sessionmaker(engine)


def test_rule_maker_checker_and_stale_payload(tmp_path: Path):
    engine, factory = sessions(tmp_path)
    maker, checker = uuid4(), uuid4()
    now = datetime(2027, 1, 8, 8)
    payload = {
        "dpd_buckets": [
            {"min_dpd": 0, "max_dpd": 30, "segment": "EARLY", "score": 10},
            {"min_dpd": 31, "max_dpd": None, "segment": "LATE", "score": 50},
        ]
    }
    with factory.begin() as session:
        row = create_draft(session, maker, "COLLECTION_PRIORITY", payload, now)
        assert row.version_no == 1 and row.state == "DRAFT"
        submit(session, maker, row.id, 1, now)
        assert row.state == "SUBMITTED"
        approve(session, checker, row.id, 2, now)
        assert row.state == "APPROVED"
        rule_id = row.id
    with factory.begin() as session:
        assert evaluate(payload, dpd=45, overdue_amount=1000) == ("LATE", 51)
        try:
            approve(session, checker, rule_id, 2, now)
        except ValueError:
            pass
        else:
            raise AssertionError("stale approval must fail")
    engine.dispose()


def test_allocation_is_deterministic_and_respects_capacity(tmp_path: Path):
    engine, factory = sessions(tmp_path)
    now = datetime(2027, 1, 8, 8)
    team_id = uuid4()
    customer_id, account_id, snapshot_id, case_id = uuid4(), uuid4(), uuid4(), uuid4()
    first, second = uuid4(), uuid4()
    with factory.begin() as session:
        session.add_all(
            [
                Team(id=team_id, code="TEAM-A", created_at=now, updated_at=now),
                AppUser(
                    id=first,
                    external_subject="fixture:first",
                    username="first",
                    capacity=1,
                    created_at=now,
                    updated_at=now,
                ),
                AppUser(
                    id=second,
                    external_subject="fixture:second",
                    username="second",
                    capacity=1,
                    created_at=now,
                    updated_at=now,
                ),
                Customer(
                    id=customer_id,
                    source_system="SYNTHETIC",
                    external_customer_id="C-1",
                    display_name="Synthetic",
                    preferred_language="en",
                ),
                Account(
                    id=account_id,
                    customer_id=customer_id,
                    team_id=team_id,
                    source_system="SYNTHETIC",
                    external_account_id="A-1",
                    product_code="RETAIL_LOAN",
                    currency="AED",
                    status="ACTIVE",
                ),
                LoanSnapshot(
                    id=snapshot_id,
                    account_id=account_id,
                    report_date=now.date(),
                    source_revision=1,
                    oldest_unpaid_due_date=now.date(),
                    overdue_amount=Decimal("1"),
                    outstanding_amount=Decimal("2"),
                    dpd=1,
                    source_run_id=uuid4(),
                    received_at=now,
                    payload_hash="x",
                ),
                CaseRecord(
                    id=case_id,
                    account_id=account_id,
                    snapshot_id=snapshot_id,
                    opened_at=now,
                    status="OPEN",
                ),
            ]
        )
        assignment = allocate(session, case_id, [second, first], now)
        assert assignment.collector_id == min((first, second), key=str)
        assert session.scalar(select(Assignment.id).where(Assignment.case_id == case_id))
    engine.dispose()
