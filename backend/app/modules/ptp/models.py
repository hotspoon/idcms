from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Numeric, Unicode, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class PromiseToPay(Base):
    __tablename__ = "promise_to_pay"
    __table_args__ = (
        CheckConstraint("amount_aed > 0", name="amount_positive"),
        CheckConstraint(
            "status IN ('PENDING','ACTIVE','KEPT','PARTIAL','BROKEN','CANCELLED')", name="status"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    case_id: Mapped[UUID] = mapped_column(Uuid)
    collector_id: Mapped[UUID] = mapped_column(Uuid)
    amount_aed: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    due_date: Mapped[date] = mapped_column()
    status: Mapped[str] = mapped_column(Unicode(16))
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    supersedes_id: Mapped[UUID | None] = mapped_column(Uuid)


class PaymentMatch(Base):
    __tablename__ = "payment_match"
    __table_args__ = (CheckConstraint("matched_amount_aed > 0", name="amount_positive"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    payment_id: Mapped[UUID] = mapped_column(Uuid, unique=True)
    promise_id: Mapped[UUID] = mapped_column(Uuid)
    matched_amount_aed: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    matched_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
