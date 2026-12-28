"""Provision the deterministic synthetic references required by feed fixtures."""

from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import Settings
from app.core.db import build_engine
from app.modules.cases.models import Customer
from app.modules.identity.models import Team
from app.modules.identity.seed import fixture_id


def seed_ingestion(session, now: datetime) -> bool:
    changed = False
    team_id = fixture_id("team:DEMO-T1")
    if session.scalar(select(Team).where(Team.code == "DEMO-T1")) is None:
        session.add(Team(id=team_id, code="DEMO-T1", created_at=now, updated_at=now))
        changed = True
    customer_id = fixture_id("customer:DEMO-C-001")
    if (
        session.scalar(
            select(Customer).where(
                Customer.source_system == "SYNTHETIC",
                Customer.external_customer_id == "DEMO-C-001",
            )
        )
        is None
    ):
        session.add(
            Customer(
                id=customer_id,
                source_system="SYNTHETIC",
                external_customer_id="DEMO-C-001",
                display_name="Synthetic Feed Customer",
                preferred_language="en",
            )
        )
        changed = True
    return changed


def main() -> None:
    settings = Settings()
    engine = build_engine(settings)
    try:
        from sqlalchemy.orm import sessionmaker

        with sessionmaker(engine).begin() as session:
            changed = seed_ingestion(session, datetime.now(UTC).replace(tzinfo=None))
        print(
            "Synthetic ingestion references created."
            if changed
            else "Synthetic ingestion references already exist."
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
