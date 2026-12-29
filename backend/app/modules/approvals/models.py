from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Numeric, Unicode, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import UTC_DATETIME, Base


class ApprovalRequest(Base):
    __tablename__ = "approval_request"
    __table_args__ = (
        CheckConstraint("status IN ('PENDING','APPROVED','REJECTED')", name="status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    case_id: Mapped[UUID] = mapped_column(Uuid)
    requested_by: Mapped[UUID] = mapped_column(Uuid)
    decided_by: Mapped[UUID | None] = mapped_column(Uuid)
    amount_aed: Mapped[Decimal] = mapped_column(Numeric(19, 2))
    status: Mapped[str] = mapped_column(Unicode(16))
    created_at: Mapped[datetime] = mapped_column(UTC_DATETIME)
    decided_at: Mapped[datetime | None] = mapped_column(UTC_DATETIME)
